
import os
import json
import uuid
import asyncio
import smtplib
import gspread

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

from decoration_agent import handle_decoration


# ==================================================
# ENVIRONMENT
# ==================================================

load_dotenv()

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
GMAIL_ADDRESS = os.getenv("GMAIL_ADDRESS")
GMAIL_APP_PASSWORD = os.getenv("GMAIL_APP_PASSWORD")
GOOGLE_SHEET_ID = os.getenv("GOOGLE_SHEET_ID")

client = Groq(api_key=GROQ_API_KEY)


# ==================================================
# EVENT DATA INITIALIZATION
# ==================================================

def initialize_event_data(context):

    if "event_data" not in context.user_data:

        context.user_data["event_data"] = {
            "event": "",
            "guests": None,
            "overall_budget": None,
            "decoration_budget": None,
            "date": "",
            "email": "",
            "event_id": ""
        }

    data = context.user_data["event_data"]

    # Migrate data from the older version.
    if "overall_budget" not in data:
        data["overall_budget"] = data.get("budget")

    if "decoration_budget" not in data:
        data["decoration_budget"] = None

    if not data.get("event_id"):
        data["event_id"] = str(uuid.uuid4())[:8].upper()

    # Backward compatibility with existing code.
    data["budget"] = data.get("overall_budget")

    context.user_data["event_data"] = data

    return data


# ==================================================
# GOOGLE SHEETS - EVENTS
# ==================================================

def save_event(data):

    gc = gspread.service_account(
        filename="credentials.json"
    )

    spreadsheet = gc.open_by_key(GOOGLE_SHEET_ID)

    sheet = spreadsheet.worksheet("Events")

    event_id = data["event_id"]

    row_data = [
        data["event"],
        data["guests"],
        data["overall_budget"],
        data["date"],
        "Planned",
        event_id
    ]

    # Prevent duplicate event rows.
    existing_ids = sheet.col_values(6)

    if event_id in existing_ids:

        row_number = existing_ids.index(event_id) + 1

        sheet.update(
            f"A{row_number}:F{row_number}",
            [row_data]
        )

    else:

        sheet.append_row(row_data)


# ==================================================
# GMAIL
# ==================================================

def send_email(data):

    msg = EmailMessage()

    msg["Subject"] = "Utsav Copilot - Event Confirmation"
    msg["From"] = GMAIL_ADDRESS
    msg["To"] = data["email"]

    decoration_budget = data.get("decoration_budget")

    msg.set_content(f"""
Hello!

Your event has been saved successfully!

Event: {data['event']}
Guests: {data['guests']}
Overall Event Budget: Rs. {data['overall_budget']}
Decoration Budget: Rs. {
    decoration_budget if decoration_budget is not None
    else 'Not specified'
}
Date: {data['date']}
Event ID: {data['event_id']}

Thank you for using Utsav Copilot!

Your AI Event Planning Assistant.
""")

    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:

        server.login(
            GMAIL_ADDRESS,
            GMAIL_APP_PASSWORD
        )

        server.send_message(msg)


# ==================================================
# START COMMAND
# ==================================================

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):

    initialize_event_data(context)

    await update.message.reply_text(
        "🎉 Welcome to Utsav Copilot!\n\n"
        "Your AI Event Planning Assistant.\n\n"
        "Available Commands:\n\n"
        "/event - Plan your event\n"
        "/decoration - Plan decorations\n"
        "/preview - View collected details\n\n"
        "Let's plan your event!"
    )


# ==================================================
# EVENT MODE
# ==================================================

async def event_start(update: Update, context: ContextTypes.DEFAULT_TYPE):

    initialize_event_data(context)

    context.user_data["decoration_mode"] = False

    await update.message.reply_text(
        "🎉 Event Planning Mode Activated!\n\n"
        "Previously collected details are preserved.\n"
        "Tell me what you want to add or update."
    )


# ==================================================
# DECORATION MODE
# ==================================================

async def decoration_start(update: Update, context: ContextTypes.DEFAULT_TYPE):

    initialize_event_data(context)

    context.user_data["decoration_mode"] = True

    await update.message.reply_text(
        "🎨 Decoration Planning Mode Activated!\n\n"
        "Your event details are available.\n"
        "Tell me your decoration preferences."
    )


# ==================================================
# EVENT PREVIEW
# ==================================================

async def preview(update: Update, context: ContextTypes.DEFAULT_TYPE):

    data = initialize_event_data(context)

    decoration = context.user_data.get(
        "decoration_data", {}
    )

    message = (
        "📋 YOUR EVENT PREVIEW\n\n"
        f"Event: {data.get('event') or 'Not specified'}\n"
        f"Guests: {data.get('guests') or 'Not specified'}\n"
        f"Date: {data.get('date') or 'Not specified'}\n"
        f"Email: {data.get('email') or 'Not specified'}\n"
        f"Event ID: {data.get('event_id')}\n\n"
        "💰 BUDGET DETAILS\n"
        f"Overall Budget: ₹{data.get('overall_budget') if data.get('overall_budget') is not None else 'Not specified'}\n"
        f"Decoration Budget: ₹{data.get('decoration_budget') if data.get('decoration_budget') is not None else 'Not specified'}\n\n"
    )

    if decoration:

        message += (
            "🎨 DECORATION DETAILS\n"
            f"Theme: {decoration.get('theme') or 'Not specified'}\n"
            f"Colors: {', '.join(decoration.get('colors', [])) or 'Not specified'}\n"
            f"Location: {decoration.get('location_type') or 'Not specified'}\n"
            f"Status: {decoration.get('status') or 'Not specified'}\n\n"
        )

    message += "📌 Booking Status: Not confirmed."

    await update.message.reply_text(message)


# ==================================================
# EVENT AGENT
# ==================================================

async def handle_event(update: Update, context: ContextTypes.DEFAULT_TYPE):

    user_message = update.message.text.strip()

    old_data = initialize_event_data(context)

    history = context.user_data.setdefault(
        "history", []
    )

    system_prompt = f"""
You are Utsav Copilot, an intelligent event planning assistant.

CURRENT EVENT DETAILS:
{json.dumps(old_data)}

Collect:
1. Event name
2. Number of guests
3. Overall event budget
4. Date
5. Email

RULES:

- Remember all previously collected information.
- Never ask again for known information.
- Keep answers short and direct.
- Do not repeat the full event plan on every message.
- overall_budget means the total event budget.
- decoration_budget is separate.
- Never overwrite overall_budget with a decoration budget.
- If the user explicitly gives an overall budget, update overall_budget.
- If the user explicitly gives a decoration budget, update decoration_budget.
- Never invent missing information.
- Ask only for missing fields.
- Date should preferably be YYYY-MM-DD.
- Guests and budgets must be positive.
- Email is required before saving.
- Do not claim an event has been saved before approval.

Set ready_to_save to true only when all five required event fields
are available.

Return ONLY JSON:

{{
    "reply": "Short response",
    "event_data": {{
        "event": "",
        "guests": null,
        "overall_budget": null,
        "decoration_budget": null,
        "date": "",
        "email": ""
    }},
    "ready_to_save": false
}}
"""

    messages = [
        {"role": "system", "content": system_prompt}
    ]

    messages.extend(history[-10:])

    messages.append({
        "role": "user",
        "content": user_message
    })

    try:

        response = await asyncio.to_thread(
            lambda: client.chat.completions.create(
                model="openai/gpt-oss-120b",
                messages=messages,
                response_format={"type": "json_object"}
            )
        )

        result = json.loads(
            response.choices[0].message.content
        )

        new_data = result.get("event_data", {})

        # Preserve existing information.
        merged_data = old_data.copy()

        for field in [
            "event",
            "guests",
            "overall_budget",
            "decoration_budget",
            "date",
            "email"
        ]:

            value = new_data.get(field)

            if value is not None and value != "":
                merged_data[field] = value

        merged_data["budget"] = merged_data.get("overall_budget")

        context.user_data["event_data"] = merged_data

        history.append({
            "role": "user",
            "content": user_message
        })

        history.append({
            "role": "assistant",
            "content": result.get("reply", "")
        })

        context.user_data["history"] = history[-20:]

        await update.message.reply_text(
            result.get("reply", "Event details updated.")
        )

        required_fields = [
            merged_data.get("event"),
            merged_data.get("guests"),
            merged_data.get("overall_budget"),
            merged_data.get("date"),
            merged_data.get("email")
        ]

        if (
            result.get("ready_to_save") is True
            and all(
                value is not None and value != ""
                for value in required_fields
            )
        ):

            context.user_data["pending_event"] = merged_data.copy()
            context.user_data["awaiting_approval"] = True

            await update.message.reply_text(
                "Would you like me to save this event "
                "and send a confirmation email?\n\n"
                "Reply YES or NO."
            )

    except Exception as e:

        print("EVENT AGENT ERROR:", str(e))

        await update.message.reply_text(
            "Sorry! Something went wrong. Please try again."
        )


# ==================================================
# MAIN MESSAGE ROUTER
# ==================================================

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):

    user_message = update.message.text.strip()

    initialize_event_data(context)

    # Decoration workflow.
    if context.user_data.get("decoration_mode"):

        await handle_decoration(client, update, context)
        return

    # Event approval workflow.
    if context.user_data.get("awaiting_approval"):

        answer = user_message.lower()

        if answer in ["yes", "yes save", "confirm", "ok", "okay"]:

            data = context.user_data.get("pending_event")

            try:

                await asyncio.to_thread(save_event, data)

                await asyncio.to_thread(send_email, data)

                context.user_data["awaiting_approval"] = False
                context.user_data["pending_event"] = None

                await update.message.reply_text(
                    "🎉 Event successfully confirmed!\n\n"
                    "✅ Saved to Google Sheets\n"
                    f"📧 Email sent to {data['email']}"
                )

            except Exception as e:

                print("SAVE ERROR:", str(e))

                await update.message.reply_text(
                    "Event could not be saved. "
                    "Please check the terminal error."
                )

            return

        elif answer in ["no", "cancel", "don't save", "dont save"]:

            context.user_data["awaiting_approval"] = False
            context.user_data["pending_event"] = None

            await update.message.reply_text(
                "No problem! Your event was not saved."
            )

            return

        else:

            await update.message.reply_text(
                "Please reply YES to save or NO to cancel."
            )

            return

    # Default event workflow.
    await handle_event(update, context)


# ==================================================
# MAIN APPLICATION
# ==================================================

def main():

    required = [
        TELEGRAM_BOT_TOKEN,
        GROQ_API_KEY,
        GMAIL_ADDRESS,
        GMAIL_APP_PASSWORD,
        GOOGLE_SHEET_ID
    ]

    if not all(required):

        raise ValueError(
            "Missing credentials in .env"
        )

    app = Application.builder().token(
        TELEGRAM_BOT_TOKEN
    ).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("event", event_start))
    app.add_handler(CommandHandler("decoration", decoration_start))
    app.add_handler(CommandHandler("preview", preview))

    app.add_handler(
        MessageHandler(
            filters.TEXT & ~filters.COMMAND,
            handle_message
        )
    )

    print("Utsav Copilot is running...")

    app.run_polling()


if __name__ == "__main__":
    main()
