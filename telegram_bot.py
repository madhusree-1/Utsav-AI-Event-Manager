
import os
import json
import uuid
import asyncio
import smtplib
import re
import html
import hmac
import hashlib
import threading
import urllib.request

from datetime import datetime, date, timedelta
from dateutil import parser as date_parser
from urllib.parse import quote

from dotenv import load_dotenv
from groq import Groq
from email.message import EmailMessage

from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters
)

from flask import Flask, request

from decoration_agent import handle_decoration

from sheets import (
    save_event,
    get_event_by_id,
    update_event_status
)


# ==================================================
# 1. ENVIRONMENT CONFIGURATION
# ==================================================

load_dotenv()

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
GROQ_API_KEY = os.getenv("GROQ_API_KEY")

GMAIL_ADDRESS = os.getenv("GMAIL_ADDRESS")
GMAIL_APP_PASSWORD = os.getenv("GMAIL_APP_PASSWORD")

GOOGLE_SHEET_ID = os.getenv("GOOGLE_SHEET_ID")

MANAGER_EMAIL = os.getenv("MANAGER_EMAIL")
APPROVAL_SECRET = os.getenv("APPROVAL_SECRET")
APPROVAL_BASE_URL = os.getenv("APPROVAL_BASE_URL")

client = Groq(api_key=GROQ_API_KEY) if GROQ_API_KEY else None

flask_app = Flask(__name__)


# ==================================================
# 2. INITIALIZE EVENT DATA
# ==================================================

def initialize_event_data(context):

    data = context.user_data.setdefault(
        "event_data",
        {
            "event": "",
            "guests": None,
            "overall_budget": None,
            "decoration_budget": None,
            "date": "",
            "email": "",
            "event_id": ""
        }
    )

    data.setdefault("event", "")
    data.setdefault("guests", None)
    data.setdefault("overall_budget", data.get("budget"))
    data.setdefault("decoration_budget", None)
    data.setdefault("date", "")
    data.setdefault("email", "")

    if not data.get("event_id"):
        data["event_id"] = str(uuid.uuid4())[:8].upper()

    data["budget"] = data.get("overall_budget")

    context.user_data["event_data"] = data

    return data


# ==================================================
# 3. GREETING AND GUEST COUNT HELPERS
# ==================================================

def is_greeting(text):

    greetings = {
        "hi",
        "hello",
        "hey",
        "hii",
        "hiii",
        "good morning",
        "good afternoon",
        "good evening"
    }

    return text.strip().lower() in greetings


def normalize_guests(value):

    if value is None:
        return None

    text = str(value).strip().replace(",", "")

    if not re.fullmatch(r"\d+", text):
        return None

    try:
        guests = int(text)

        if guests <= 0:
            return None

        return guests

    except (ValueError, TypeError):
        return None


def extract_guest_count(text):

    patterns = [
        r"(?<![-\d.])(\d[\d,]*)\s*(?:guests?|people|persons?|members|pax)\b",
        r"\b(?:guests?|people|persons?|members|pax)\s*(?:are|:)?\s*(?<![-\d.])(\d[\d,]*)\b"
    ]

    for pattern in patterns:

        match = re.search(
            pattern,
            text,
            re.IGNORECASE
        )

        if match:
            return normalize_guests(match.group(1))

    return None


def get_next_missing_question(data):

    if not data.get("event"):
        return (
            "What event are you planning? "
            "For example, Birthday, Wedding or Engagement."
        )

    if not data.get("guests"):
        return "How many guests are you expecting?"

    if not data.get("overall_budget"):
        return "What is your overall event budget in INR?"

    if not data.get("date"):
        return "When is your event scheduled?"

    if not data.get("email"):
        return "Please share your email address."

    return None


# ==================================================
# 4. DATE DETECTION AND VALIDATION
# ==================================================

def is_date_input(value):

    if not value:
        return False

    text = str(value).strip().lower()

    month_names = (
        r"jan|january|feb|february|mar|march|apr|april|may|jun|june|"
        r"jul|july|aug|august|sep|sept|september|oct|october|nov|"
        r"november|dec|december"
    )

    # Month names: 39 December, 25 Dec 2026, etc.

    if re.search(
        rf"\b({month_names})\b",
        text,
        re.IGNORECASE
    ):
        return True

    # Numeric dates: 25/12/2026, 2026-12-25, etc.

    if re.search(
        r"\b\d{1,4}[/-]\d{1,2}(?:[/-]\d{1,4})?\b",
        text
    ):
        return True

    # Relative dates.

    if re.search(
        r"\b(today|tomorrow|day after tomorrow)\b",
        text
    ):
        return True

    return False


def normalize_date(value):

    if not value:
        return None

    text = str(value).strip()

    today = date.today()

    # ----------------------------------------------
    # RELATIVE DATES
    # ----------------------------------------------

    if text.lower() == "today":

        return today.strftime("%Y-%m-%d")

    if text.lower() == "tomorrow":

        return (
            today + timedelta(days=1)
        ).strftime("%Y-%m-%d")

    if text.lower() == "day after tomorrow":

        return (
            today + timedelta(days=2)
        ).strftime("%Y-%m-%d")

    # ----------------------------------------------
    # CHECK WHETHER YEAR WAS PROVIDED
    # ----------------------------------------------

    has_year = bool(
        re.search(
            r"\b(?:19|20)\d{2}\b",
            text
        )
        or re.search(
            r"\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b",
            text
        )
    )

    default_date = datetime(
        today.year,
        1,
        1
    )

    try:

        parsed = date_parser.parse(
            text,
            dayfirst=True,
            fuzzy=True,
            default=default_date
        )

        parsed_date = parsed.date()

        # ------------------------------------------
        # EXPLICIT PAST DATE
        # ------------------------------------------

        if has_year and parsed_date < today:
            return None

        # ------------------------------------------
        # YEAR NOT PROVIDED
        # USE NEXT UPCOMING OCCURRENCE
        # ------------------------------------------

        if not has_year and parsed_date < today:

            try:

                parsed_date = parsed_date.replace(
                    year=parsed_date.year + 1
                )

            except ValueError:

                return None

        return parsed_date.strftime("%Y-%m-%d")

    except (
        ValueError,
        TypeError,
        OverflowError
    ):

        return None


def valid_date(value):

    return normalize_date(value) is not None


# ==================================================
# 5. CUSTOMER EMAIL
# ==================================================

def send_customer_email(data, approved=True):

    try:

        msg = EmailMessage()

        msg["From"] = GMAIL_ADDRESS
        msg["To"] = data["email"]

        if approved:

            msg["Subject"] = "Utsav Copilot - Event Approved"

            body = (
                f"Hello!\n\n"
                f"Your event has been approved!\n\n"
                f"Event: {data['event']}\n"
                f"Guests: {data['guests']}\n"
                f"Date: {data['date']}\n"
                f"Event ID: {data['event_id']}\n\n"
                f"Thank you for choosing Utsav Copilot!"
            )

        else:

            msg["Subject"] = "Utsav Copilot - Event Update"

            body = (
                "Hello!\n\n"
                "Your event request has not been approved.\n\n"
                f"Event ID: {data['event_id']}\n\n"
                "Thank you for considering Utsav Copilot."
            )

        msg.set_content(body)

        print("GMAIL: Connecting to SMTP server...")

        with smtplib.SMTP_SSL(
            "smtp.gmail.com",
            465,
            timeout=20
        ) as server:

            server.login(
                GMAIL_ADDRESS,
                GMAIL_APP_PASSWORD
            )

            print("GMAIL: Login successful.")

            server.send_message(msg)

        print(
            "GMAIL: Email sent successfully to",
            data["email"]
        )

        return True

    except Exception as e:

        print(
            "GMAIL ERROR:",
            type(e).__name__,
            str(e)
        )

        return False


# ==================================================
# 6. TELEGRAM CUSTOMER NOTIFICATION
# ==================================================

def send_telegram_notification(chat_id, message):

    if not TELEGRAM_BOT_TOKEN:
        raise ValueError("Telegram Bot Token is missing.")

    if not chat_id:
        raise ValueError("Customer Telegram Chat ID is missing.")

    api_url = (
        f"https://api.telegram.org/"
        f"bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    )

    payload = {
        "chat_id": chat_id,
        "text": message
    }

    request_data = json.dumps(payload).encode("utf-8")

    api_request = urllib.request.Request(
        api_url,
        data=request_data,
        headers={
            "Content-Type": "application/json"
        },
        method="POST"
    )

    try:

        with urllib.request.urlopen(
            api_request,
            timeout=20
        ) as response:

            result = json.loads(
                response.read().decode("utf-8")
            )

        if not result.get("ok"):

            raise RuntimeError(
                result.get(
                    "description",
                    "Telegram notification failed."
                )
            )

        print(
            "TELEGRAM NOTIFICATION SENT:",
            chat_id
        )

        return True

    except Exception as exc:

        print(
            "TELEGRAM NOTIFICATION ERROR:",
            repr(exc)
        )

        raise


# ==================================================
# 7. APPROVAL TOKEN GENERATION
# ==================================================

def create_approval_token(event_id):

    if not APPROVAL_SECRET:
        raise ValueError("APPROVAL_SECRET is missing.")

    secret = APPROVAL_SECRET.encode("utf-8")

    message = event_id.encode("utf-8")

    token = hmac.new(
        secret,
        message,
        hashlib.sha256
    ).hexdigest()

    return token


# ==================================================
# 8. SEND MANAGER APPROVAL EMAIL
# ==================================================

def send_manager_approval_email(data):

    if not all([
        MANAGER_EMAIL,
        APPROVAL_SECRET,
        APPROVAL_BASE_URL
    ]):

        raise ValueError(
            "Manager approval configuration missing in .env"
        )

    event_id = data["event_id"]

    token = create_approval_token(event_id)

    base_url = APPROVAL_BASE_URL.rstrip("/")

    approve_url = (
        f"{base_url}/decision/{quote(event_id)}/approve"
        f"?token={quote(token)}"
    )

    reject_url = (
        f"{base_url}/decision/{quote(event_id)}/reject"
        f"?token={quote(token)}"
    )

    msg = EmailMessage()

    msg["From"] = GMAIL_ADDRESS
    msg["To"] = MANAGER_EMAIL

    msg["Subject"] = (
        f"Utsav Copilot - Approval Required: {data['event']}"
    )

    plain_body = (
        "New event approval request\n\n"
        f"Event: {data['event']}\n"
        f"Guests: {data['guests']}\n"
        f"Date: {data['date']}\n"
        f"Overall Budget: {data['overall_budget']}\n"
        f"Customer Email: {data['email']}\n"
        f"Event ID: {event_id}\n\n"
        f"Approve: {approve_url}\n\n"
        f"Reject: {reject_url}"
    )

    msg.set_content(plain_body)

    safe_event = html.escape(str(data["event"]))
    safe_email = html.escape(str(data["email"]))

    html_body = f"""
    <html>
    <body style="font-family:Arial,sans-serif;">

        <h2>Utsav Copilot - Event Approval</h2>

        <p>A new event requires your decision.</p>

        <p><b>Event:</b> {safe_event}</p>

        <p>
            <b>Guests:</b>
            {html.escape(str(data["guests"]))}
        </p>

        <p>
            <b>Date:</b>
            {html.escape(str(data["date"]))}
        </p>

        <p>
            <b>Overall Budget:</b>
            ₹{html.escape(str(data["overall_budget"]))}
        </p>

        <p><b>Customer Email:</b> {safe_email}</p>

        <p>
            <b>Event ID:</b>
            {html.escape(str(event_id))}
        </p>

        <hr>

        <p>Choose your decision:</p>

        <p>
            <a href="{html.escape(approve_url, quote=True)}">
                Review Approval
            </a>
        </p>

        <p>
            <a href="{html.escape(reject_url, quote=True)}">
                Review Rejection
            </a>
        </p>

    </body>
    </html>
    """

    msg.add_alternative(
        html_body,
        subtype="html"
    )

    with smtplib.SMTP_SSL(
        "smtp.gmail.com",
        465,
        timeout=20
    ) as server:

        server.login(
            GMAIL_ADDRESS,
            GMAIL_APP_PASSWORD
        )

        server.send_message(msg)

    print(
        "MANAGER APPROVAL EMAIL SENT:",
        MANAGER_EMAIL
    )


# ==================================================
# 9. FLASK MANAGER APPROVAL ROUTE
# ==================================================

@flask_app.route(
    "/decision/<event_id>/<decision>",
    methods=["GET", "POST"]
)
def manager_decision(event_id, decision):

    if decision not in ("approve", "reject"):
        return "Invalid decision.", 400

    if not APPROVAL_SECRET:
        return "Approval security is not configured.", 500

    expected_token = create_approval_token(event_id)

    if request.method == "GET":

        token = request.args.get("token", "")

    else:

        token = request.form.get("token", "")

    if not hmac.compare_digest(
        token,
        expected_token
    ):

        return "Invalid approval link.", 403

    if request.method == "GET":

        action = (
            "Approve"
            if decision == "approve"
            else "Reject"
        )

        safe_event_id = html.escape(event_id)

        safe_token = html.escape(
            token,
            quote=True
        )

        return f"""
        <!DOCTYPE html>
        <html>
        <head>
            <title>Utsav Copilot Approval</title>
        </head>

        <body style="font-family:Arial;padding:30px;">

            <h2>Utsav Copilot</h2>

            <h3>Manager Decision</h3>

            <p>Selected action: <b>{action}</b></p>

            <p>Event ID: {safe_event_id}</p>

            <p>Confirm your decision below.</p>

            <form method="POST">

                <input
                    type="hidden"
                    name="token"
                    value="{safe_token}"
                >

                <button type="submit">
                    Confirm {action}
                </button>

            </form>

        </body>
        </html>
        """

    try:

        record = get_event_by_id(event_id)

        if not record:
            return "Event not found.", 404

        if record.get("Status") != "Pending Approval":

            return (
                "This event has already received a decision.",
                409
            )

        new_status = (
            "Planned"
            if decision == "approve"
            else "Not Planned"
        )

        update_event_status(
            event_id,
            new_status
        )

        customer_data = {
            "event": record.get("Event", ""),
            "guests": record.get("Guests", ""),
            "overall_budget": record.get("Overall Budget", ""),
            "date": record.get("Date", ""),
            "email": record.get("Email", ""),
            "event_id": event_id,
            "telegram_chat_id": record.get("Telegram Chat ID", "")
        }

        if decision == "approve":

            telegram_message = (
                "🎉 EVENT APPROVED!\n\n"
                f"Your event '{customer_data['event']}' "
                "has been approved by the manager.\n\n"
                f"📅 Date: {customer_data['date']}\n"
                f"🆔 Event ID: {event_id}\n\n"
                "Thank you for choosing Utsav Copilot!"
            )

        else:

            telegram_message = (
                "📢 EVENT UPDATE\n\n"
                f"Your event request '{customer_data['event']}' "
                "was not approved by the manager.\n\n"
                f"🆔 Event ID: {event_id}\n\n"
                "Thank you for considering Utsav Copilot."
            )

        email_sent = send_customer_email(
            customer_data,
            approved=(decision == "approve")
        )

        telegram_sent = False

        try:

            send_telegram_notification(
                customer_data["telegram_chat_id"],
                telegram_message
            )

            telegram_sent = True

        except Exception as telegram_error:

            print(
                "CUSTOMER TELEGRAM ERROR:",
                repr(telegram_error)
            )

        email_status = (
            "Sent"
            if email_sent
            else "Failed - check application terminal"
        )

        telegram_status = (
            "Sent"
            if telegram_sent
            else "Failed - check application terminal"
        )

        return f"""
        <html>
        <body style="font-family:Arial;padding:30px;">

            <h2>Manager Decision Recorded!</h2>

            <p>Event ID: {html.escape(event_id)}</p>

            <p>Status: <b>{html.escape(new_status)}</b></p>

            <hr>

            <p>Customer Gmail notification: {email_status}</p>

            <p>Customer Telegram notification: {telegram_status}</p>

        </body>
        </html>
        """

    except Exception as exc:

        print(
            "APPROVAL ERROR:",
            repr(exc)
        )

        return (
            "Something went wrong while processing the decision. "
            "Check the application terminal.",
            500
        )


# ==================================================
# 10. TELEGRAM START COMMAND
# ==================================================

async def start(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):

    context.user_data.clear()

    initialize_event_data(context)

    context.user_data["stage"] = "event"

    context.user_data["decoration_mode"] = False

    context.user_data[
        "awaiting_customer_confirmation"
    ] = False

    await update.message.reply_text(
        "🎉 Welcome to Utsav Copilot!\n\n"
        "Let's plan your event together.\n\n"
        "First, what event are you planning? "
        "(Example: Birthday, Wedding, Engagement)"
    )


# ==================================================
# 11. FINAL EVENT PREVIEW
# ==================================================

async def preview(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):

    data = initialize_event_data(context)

    dec = context.user_data.get(
        "decoration_data",
        {}
    )

    colors = dec.get("colors", [])

    if not isinstance(colors, list):
        colors = [str(colors)]

    preview_text = (
        "📋 FINAL EVENT PREVIEW\n\n"

        f"Event: {data.get('event') or 'Not specified'}\n"

        f"Guests: {data.get('guests') or 'Not specified'}\n"

        f"Date: {data.get('date') or 'Not specified'}\n"

        f"Email: {data.get('email') or 'Not specified'}\n"

        f"Overall budget: ₹{data.get('overall_budget') or 'Not specified'}\n"

        f"Decoration budget: ₹{data.get('decoration_budget') or 'Not specified'}\n\n"

        f"Theme: {dec.get('theme') or 'Not specified'}\n"

        f"Colors: {', '.join(colors) or 'Not specified'}\n"

        f"Location: {dec.get('location_type') or 'Not specified'}\n"

        f"Design preference: {dec.get('design_preference') or 'Not specified'}\n\n"

        "Reply YES to submit this event for manager approval, "
        "or NO to cancel."
    )

    await update.message.reply_text(preview_text)


# ==================================================
# 12. GROQ EVENT COLLECTION AGENT
# ==================================================

async def handle_event(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):

    user_text = update.message.text.strip()

    data = initialize_event_data(context)

    history = context.user_data.setdefault(
        "history",
        []
    )

    # ----------------------------------------------
    # A. EXTRACT GUEST COUNT
    # ----------------------------------------------

    extracted_guests = extract_guest_count(user_text)

    if extracted_guests is not None:

        data["guests"] = extracted_guests

    elif (
        data.get("event")
        and not data.get("guests")
        and re.fullmatch(r"\d[\d,]*", user_text)
    ):

        data["guests"] = normalize_guests(user_text)

    elif re.search(
        r"\b(?:guests?|people|persons?|members|pax)\b",
        user_text,
        re.IGNORECASE
    ):

        await update.message.reply_text(
            "Please provide a valid positive whole number "
            "of guests. Example: 150 guests."
        )

        return

    # ----------------------------------------------
    # B. CHECK CUSTOMER DATE INPUT
    # ----------------------------------------------

    customer_provided_date = is_date_input(user_text)

    parsed_customer_date = None

    if customer_provided_date:

        parsed_customer_date = normalize_date(user_text)

    # ----------------------------------------------
    # C. GROQ EXTRACTION
    # ----------------------------------------------

    prompt = f"""
You are Utsav Copilot, an AI event planning assistant.

Collect event details through natural conversation.

CURRENT EVENT DATA:
{json.dumps(data)}

Extract and update only information explicitly provided
by the customer in their latest message.

FIELDS:

1. event
   Examples: Birthday, Wedding, Engagement, Reception.

2. guests
   Must be a positive whole number.

3. overall_budget
   Positive numeric amount in INR.

4. date
   The Python application validates dates.
   Do not invent or correct dates.

5. email
   Must be a valid email address.

IMPORTANT RULES:

- Preserve previously collected information.
- Do not replace existing values with empty values.
- Update only fields provided by the customer.
- Never invent information.
- Never confuse overall_budget with decoration_budget.
- Do not ask for details already provided.
- Ask only for the next missing detail.
- Ask one concise question at a time.
- Extract multiple details when provided together.

Return ONLY valid JSON:

{{
    "reply": "Your conversational response",
    "event_data": {{
        "event": "",
        "guests": null,
        "overall_budget": null,
        "date": "",
        "email": ""
    }}
}}
"""

    messages = (
        [
            {
                "role": "system",
                "content": prompt
            }
        ]
        + history[-8:]
        + [
            {
                "role": "user",
                "content": user_text
            }
        ]
    )

    try:

        response = await asyncio.to_thread(
            lambda: client.chat.completions.create(
                model="openai/gpt-oss-120b",
                messages=messages,
                response_format={
                    "type": "json_object"
                }
            )
        )

        result = json.loads(
            response.choices[0].message.content
        )

        incoming = result.get(
            "event_data",
            {}
        )

        # ------------------------------------------
        # D. MERGE EVENT DATA
        # ------------------------------------------

        event_value = incoming.get("event")

        if event_value and str(event_value).strip():

            data["event"] = str(event_value).strip()

        ai_guests = normalize_guests(
            incoming.get("guests")
        )

        if ai_guests is not None:

            data["guests"] = ai_guests

        # Overall budget

        budget = incoming.get("overall_budget")

        if budget not in (None, ""):

            try:

                budget_value = float(
                    str(budget)
                    .replace(",", "")
                    .replace("₹", "")
                    .strip()
                )

                if budget_value > 0:

                    data["overall_budget"] = budget_value

            except (ValueError, TypeError):

                pass

        # ------------------------------------------
        # E. DATE VALIDATION
        # ------------------------------------------

        if customer_provided_date:

            if parsed_customer_date is None:

                # Invalid date: clear date and ask again.

                data["date"] = ""

            else:

                data["date"] = parsed_customer_date

        # Important:
        # Do not accept incoming AI date directly.
        # Only Python-validated customer date is stored.

        # Email

        email = incoming.get("email")

        if email:

            email = str(email).strip()

            if re.match(
                r"^[^\s@]+@[^\s@]+\.[^\s@]+$",
                email
            ):

                data["email"] = email

        # ------------------------------------------
        # F. SAVE UPDATED DATA
        # ------------------------------------------

        data["budget"] = data.get("overall_budget")

        context.user_data["event_data"] = data

        # ------------------------------------------
        # G. UPDATE HISTORY
        # ------------------------------------------

        reply = result.get(
            "reply",
            ""
        )

        history.extend([
            {
                "role": "user",
                "content": user_text
            },
            {
                "role": "assistant",
                "content": reply
            }
        ])

        context.user_data["history"] = history[-16:]

        # ------------------------------------------
        # H. INVALID DATE RESPONSE
        # ------------------------------------------

        if customer_provided_date and parsed_customer_date is None:

            await update.message.reply_text(
                "❌ That date is not valid.\n\n"
                f"You entered: {user_text}\n\n"
                "Please enter a real calendar date.\n"
                "For example: 25 December 2026."
            )

            return

        # ------------------------------------------
        # I. VALIDATE REQUIRED EVENT DETAILS
        # ------------------------------------------

        valid_event = bool(data.get("event"))

        valid_guests = (
            isinstance(data.get("guests"), int)
            and not isinstance(data.get("guests"), bool)
            and data["guests"] > 0
        )

        try:

            valid_budget = (
                float(data.get("overall_budget")) > 0
            )

        except (ValueError, TypeError):

            valid_budget = False

        valid_event_date = valid_date(
            data.get("date")
        )

        valid_email = bool(
            re.match(
                r"^[^\s@]+@[^\s@]+\.[^\s@]+$",
                str(data.get("email", ""))
            )
        )

        required_ok = all([
            valid_event,
            valid_guests,
            valid_budget,
            valid_event_date,
            valid_email
        ])

        # ------------------------------------------
        # J. ASK NEXT MISSING QUESTION
        # ------------------------------------------

        if not required_ok:

            next_question = get_next_missing_question(data)

            await update.message.reply_text(
                next_question
            )

            return

        # ------------------------------------------
        # K. EVENT DETAILS COMPLETED
        # ------------------------------------------

        context.user_data["stage"] = "decoration"

        context.user_data["decoration_mode"] = True

        await update.message.reply_text(
            "Great! All your event details have been collected. 🎉\n\n"

            f"Event: {data['event']}\n"
            f"Guests: {data['guests']}\n"
            f"Overall Budget: ₹{data['overall_budget']}\n"
            f"Date: {data['date']}\n\n"

            "Now let's plan your decorations! 🎨\n"
            "What decoration theme would you like?"
        )

    except Exception as exc:

        print(
            "EVENT AGENT ERROR:",
            repr(exc)
        )

        await update.message.reply_text(
            "I couldn't process that message. "
            "Please send that detail once more."
        )


# ==================================================
# 13. MAIN TELEGRAM MESSAGE HANDLER
# ==================================================

async def handle_message(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):

    user_text = update.message.text.strip()

    initialize_event_data(context)

    stage = context.user_data.get("stage")
    # CHECK LATEST MANAGER APPROVAL STATUS
    if stage == "manager_approval_pending":

        data = context.user_data.get("event_data", {})
        event_id = data.get("event_id")

        if event_id:
            try:
                record = await asyncio.to_thread(
                    get_event_by_id,
                    event_id
                )

                if record:
                    status = str(
                        record.get("Status", "")
                    ).strip().lower()

                    if status == "planned":
                        context.user_data["stage"] = "event_confirmed"
                        stage = "event_confirmed"

                    elif status == "not planned":
                        context.user_data["stage"] = "event_rejected"
                        stage = "event_rejected"

            except Exception as exc:
                print("STATUS CHECK ERROR:", repr(exc))

    # ----------------------------------------------
    # A. FIRST MESSAGE - NO /START REQUIRED
    # ----------------------------------------------

    if stage is None:

        context.user_data["stage"] = "event"

        stage = "event"

        if is_greeting(user_text):

            await update.message.reply_text(
                "🎉 Hello! Welcome to Utsav Copilot!\n\n"
                "I'm your AI event planning assistant.\n\n"
                "I can help you plan birthdays, weddings, "
                "engagements and other events.\n\n"
                "What event are you planning?"
            )

            return

    # ----------------------------------------------
    # B. GREETING DURING EVENT COLLECTION
    # ----------------------------------------------

    if stage == "event" and is_greeting(user_text):

        data = initialize_event_data(context)

        question = get_next_missing_question(data)

        await update.message.reply_text(
            "Hello! Let's continue planning your event. 😊\n\n"
            + question
        )

        return

    # ----------------------------------------------
    # C. DECORATION AND DESIGN
    # ----------------------------------------------

    if stage in ("decoration", "design"):

        await handle_decoration(
            client,
            update,
            context
        )

        decoration = context.user_data.get(
            "decoration_data",
            {}
        )

        complete = (
            decoration.get("status")
            == "ready_for_recommendations"
        )

        if complete and stage == "decoration":

            context.user_data["stage"] = "design"

            await update.message.reply_text(
                "Decoration requirements collected! 🎨\n\n"
                "Do you have a specific design preference? "
                "Describe it briefly, or type SKIP."
            )

            return

        if stage == "design":

            if user_text.lower() != "skip":

                decoration["design_preference"] = user_text

            context.user_data[
                "decoration_data"
            ] = decoration

            data = initialize_event_data(context)

            data["decoration_budget"] = decoration.get(
                "budget"
            )

            context.user_data["event_data"] = data

            context.user_data[
                "stage"
            ] = "customer_confirmation"

            await preview(
                update,
                context
            )

            return

        return

    # ----------------------------------------------
    # D. CUSTOMER CONFIRMATION
    # ----------------------------------------------

    if stage == "customer_confirmation":

        if user_text.lower() in {
            "yes",
            "confirm",
            "submit"
        }:

            data = initialize_event_data(context)

            try:

                data["telegram_chat_id"] = (
                    update.effective_chat.id
                )

                context.user_data["event_data"] = data

                await asyncio.to_thread(
                    save_event,
                    data,
                    "Pending Approval"
                )

                await asyncio.to_thread(
                    send_manager_approval_email,
                    data
                )

                context.user_data[
                    "stage"
                ] = "manager_approval_pending"

                await update.message.reply_text(
                    "✅ Your event has been submitted successfully!\n\n"
                    "📩 Manager approval email sent.\n"
                    "⏳ Your event is waiting for the manager's decision.\n\n"
                    "I'll notify you here on Telegram and by email "
                    "when the manager makes a decision."
                )

            except Exception as exc:

                print(
                    "SUBMISSION ERROR:",
                    repr(exc)
                )

                await update.message.reply_text(
                    "Your event could not be fully submitted.\n"
                    "Please check the application terminal."
                )

        elif user_text.lower() in {
            "no",
            "cancel"
        }:

            context.user_data["stage"] = "cancelled"

            await update.message.reply_text(
                "No problem. Your event submission has been cancelled."
            )

        else:

            await update.message.reply_text(
                "Please reply YES to submit or NO to cancel."
            )

        return
    # EVENT CONFIRMED
    if stage == "event_confirmed":

        if is_greeting(user_text):
            await update.message.reply_text(
                "Hello! 🎉\n\n"
                "Great news! Your event has been confirmed "
                "successfully.\n\n"
                "Your event is now officially planned.\n\n"
                "How can I help you today? You can ask me "
                "about decoration ideas, pictures or event updates."
            )
        else:
            await update.message.reply_text(
                "🎉 Your event is already confirmed!\n\n"
            )

        return

    # EVENT REJECTED
    if stage == "event_rejected":

        await update.message.reply_text(
            "Your event request was not approved by the manager.\n"
            "Please contact us if you need further assistance."
        )

        return
    # ----------------------------------------------
    # E. WAITING FOR MANAGER DECISION
    # ----------------------------------------------

    if stage == "manager_approval_pending":

        await update.message.reply_text(
            "⏳ Your event is waiting for the manager's decision. "
            "I'll notify you here and by email once it is updated."
        )

        return

    # ----------------------------------------------
    # F. CANCELLED CONVERSATION
    # ----------------------------------------------

    if stage == "cancelled":

        if (
            is_greeting(user_text)
            or user_text.lower() in {
                "restart",
                "new event",
                "start again"
            }
        ):

            context.user_data.clear()

            initialize_event_data(context)

            context.user_data["stage"] = "event"

            await update.message.reply_text(
                "Welcome back to Utsav Copilot! 🎉\n\n"
                "What event would you like to plan?"
            )

            return

        await update.message.reply_text(
            "This event request was cancelled. "
            "Send 'new event' to start again."
        )

        return

    # ----------------------------------------------
    # G. EVENT COLLECTION
    # ----------------------------------------------

    await handle_event(
        update,
        context
    )


# ==================================================
# 14. MAIN APPLICATION
# ==================================================

def main():

    required = [
        TELEGRAM_BOT_TOKEN,
        GROQ_API_KEY,
        GMAIL_ADDRESS,
        GMAIL_APP_PASSWORD,
        GOOGLE_SHEET_ID,
        MANAGER_EMAIL,
        APPROVAL_SECRET,
        APPROVAL_BASE_URL
    ]

    if not all(required):

        raise ValueError(
            "Missing credentials or approval settings in .env"
        )

    # Start Flask approval server.

    approval_thread = threading.Thread(
        target=lambda: flask_app.run(
            host="0.0.0.0",
            port=5000,
            debug=False,
            use_reloader=False
        ),
        daemon=True
    )

    approval_thread.start()

    # Start Telegram bot.

    app = (
        Application.builder()
        .token(TELEGRAM_BOT_TOKEN)
        .build()
    )

    app.add_handler(
        CommandHandler("start", start)
    )

    app.add_handler(
        CommandHandler("preview", preview)
    )

    app.add_handler(
        MessageHandler(
            filters.TEXT & ~filters.COMMAND,
            handle_message
        )
    )

    print("Utsav Copilot Telegram Bot is running...")

    print(
        "Manager Approval Flask Server is running on port 5000..."
    )

    app.run_polling()


# ==================================================
# 15. APPLICATION ENTRY POINT
# ==================================================

if __name__ == "__main__":

    main()
