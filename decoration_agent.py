
import os
import json
import uuid
import asyncio
import urllib.parse
import urllib.request
import gspread

from dotenv import load_dotenv


# ---------------- ENVIRONMENT ----------------

load_dotenv()

GOOGLE_SHEET_ID = os.getenv("GOOGLE_SHEET_ID")
PIXABAY_API_KEY = os.getenv("PIXABAY_API_KEY")


# ---------------- EVENT ID ----------------

def get_event_id(context):

    event_data = context.user_data.setdefault("event_data", {})

    if not event_data.get("event_id"):
        event_data["event_id"] = str(uuid.uuid4())[:8].upper()

    return event_data["event_id"]


# ---------------- GOOGLE SHEETS ----------------

def save_decoration(data, event_id, event_data):

    if not GOOGLE_SHEET_ID:
        raise ValueError("GOOGLE_SHEET_ID is missing in .env")

    gc = gspread.service_account(filename="credentials.json")

    spreadsheet = gc.open_by_key(GOOGLE_SHEET_ID)

    worksheet = spreadsheet.worksheet("Decorations")

    row_data = [
        event_id,
        data.get("event_type", ""),
        data.get("theme", ""),
        ", ".join(data.get("colors", [])),
        data.get("location_type", ""),
        data.get("budget"),
        data.get("design_preference", ""),
        data.get("status", "collecting")
    ]

    # Find existing decoration record using Event ID.
    event_ids = worksheet.col_values(1)

    if event_id in event_ids:

        row_number = event_ids.index(event_id) + 1

        # Update the existing row instead of adding duplicates.
        worksheet.update(
            f"A{row_number}:H{row_number}",
            [row_data]
        )

    else:

        worksheet.append_row(row_data)

    return True


# ---------------- PIXABAY IMAGE SEARCH ----------------

def search_pixabay_images(query):

    if not PIXABAY_API_KEY:
        print("PIXABAY_API_KEY is missing in .env")
        return []

    params = {
        "key": PIXABAY_API_KEY,
        "q": query,
        "image_type": "photo",
        "orientation": "horizontal",
        "safesearch": "true",
        "per_page": 4
    }

    url = (
        "https://pixabay.com/api/?"
        + urllib.parse.urlencode(params)
    )

    try:

        request = urllib.request.Request(
            url,
            headers={"User-Agent": "UtsavCopilot/1.0"}
        )

        with urllib.request.urlopen(request, timeout=15) as response:
            result = json.loads(response.read().decode("utf-8"))

        return [
            image["webformatURL"]
            for image in result.get("hits", [])
            if image.get("webformatURL")
        ][:4]

    except Exception as e:

        print("PIXABAY ERROR:", str(e))
        return []


# ---------------- BUILD DECORATION QUERY ----------------

def build_decoration_query(data):

    event_type = data.get("event_type", "")
    theme = data.get("theme", "")

    colors = data.get("colors", [])

    if isinstance(colors, list):
        colors = " ".join(str(color) for color in colors)

    location = data.get("location_type", "")
    design = data.get("design_preference", "")

    query_parts = [
        event_type,
        theme,
        colors,
        location,
        design,
        "event decoration"
    ]

    query = " ".join(
        str(part).strip()
        for part in query_parts
        if part
    )

    return query


# ---------------- SEND DECORATION PHOTOS ----------------

async def send_decoration_photos(update, context, data):

    query = build_decoration_query(data)

    last_query = context.user_data.get(
        "last_decoration_image_query"
    )

    if last_query == query:
        return

    await update.message.reply_text(
        "🎨 Searching decoration designs based on your preferences..."
    )

    image_urls = await asyncio.to_thread(
        search_pixabay_images,
        query
    )

    if not image_urls:

        await update.message.reply_text(
            "Sorry! I couldn't find matching decoration images right now."
        )

        return

    sent_count = 0

    for image_url in image_urls:

        try:

            await context.bot.send_photo(
                chat_id=update.effective_chat.id,
                photo=image_url
            )

            sent_count += 1

        except Exception as e:

            print("IMAGE SEND ERROR:", str(e))

    if sent_count > 0:

        context.user_data["last_decoration_image_query"] = query

        await update.message.reply_text(
            "✨ Here are some decoration inspirations based on your preferences!"
        )


# ---------------- DECORATION AGENT ----------------

async def handle_decoration(client, update, context):

    user_message = update.message.text.strip()

    event_data = context.user_data.setdefault(
        "event_data",
        {}
    )

    # Initialize decoration data.
    if "decoration_data" not in context.user_data:

        context.user_data["decoration_data"] = {
            "event_type": event_data.get("event", ""),
            "theme": "",
            "colors": [],
            "location_type": "",
            "budget": event_data.get("decoration_budget"),
            "design_preference": "",
            "status": "collecting"
        }

    if "decoration_history" not in context.user_data:
        context.user_data["decoration_history"] = []

    old_data = context.user_data["decoration_data"]
    history = context.user_data["decoration_history"]

    event_id = get_event_id(context)

    # ---------------- SYSTEM PROMPT ----------------

    system_prompt = f"""
You are the Decoration Planning Agent for Utsav Copilot.

Your job is to collect and remember decoration requirements.

EVENT INFORMATION ALREADY AVAILABLE:

{json.dumps(event_data)}

CURRENT DECORATION DETAILS:

{json.dumps(old_data)}

Collect these details:

1. Event type
2. Theme
3. Preferred colours
4. Location type (Indoor or Outdoor)
5. Decoration budget in INR
6. Design preference (optional)

IMPORTANT RULES:

- Use the existing event information.
- Do not ask again for information already available.
- If event type is already known, preserve it.
- If customer says "pink birthday decoration",
  identify Birthday as event type and Pink as colour.
- If customer says "indoor decorations", update location_type.
- If customer says "decoration budget 5000",
  update decoration budget only.
- NEVER modify the overall event budget.
- Never confuse overall event budget with decoration budget.
- Remember previously collected details.
- Update details when the customer explicitly changes them.
- Ask only for important missing information.
- Never invent a budget.
- Never invent indoor or outdoor preference.
- Budget must be a positive number.
- Keep responses short and direct.
- Do not generate long decoration descriptions unless requested.
- Do not claim images have been retrieved.

Set ready_for_images to true only when:
event type, colours, location type and budget are available.

Return ONLY valid JSON:

{{
    "reply": "Short conversational response",
    "decoration_data": {{
        "event_type": "",
        "theme": "",
        "colors": [],
        "location_type": "",
        "budget": null,
        "design_preference": "",
        "status": "collecting"
    }},
    "ready_for_images": false
}}
"""

    messages = [
        {
            "role": "system",
            "content": system_prompt
        }
    ]

    messages.extend(history[-10:])

    messages.append({
        "role": "user",
        "content": user_message
    })

    # ---------------- GROQ API CALL ----------------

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

        new_data = result.get("decoration_data", {})

        # ---------------- PRESERVE OLD DATA ----------------

        merged_data = old_data.copy()

        allowed_fields = [
            "event_type",
            "theme",
            "colors",
            "location_type",
            "budget",
            "design_preference"
        ]

        for field in allowed_fields:

            new_value = new_data.get(field)

            if new_value is not None and new_value != "":
                if new_value != []:
                    merged_data[field] = new_value

        # Use existing event type if decoration event type is missing.
        if not merged_data.get("event_type"):
            merged_data["event_type"] = event_data.get("event", "")

        # ---------------- VALIDATION ----------------

        colors = merged_data.get("colors", [])

        if not isinstance(colors, list):
            colors = [str(colors)]

        merged_data["colors"] = colors

        required_fields = [
            merged_data.get("event_type"),
            merged_data.get("colors"),
            merged_data.get("location_type"),
            merged_data.get("budget")
        ]

        is_complete = all(
            value is not None and value != "" and value != []
            for value in required_fields
        )

        ready_for_images = (
            result.get("ready_for_images") is True
            and is_complete
        )

        if ready_for_images:
            merged_data["status"] = "ready_for_recommendations"
        else:
            merged_data["status"] = "collecting"

        # ---------------- UPDATE MEMORY ----------------

        context.user_data["decoration_data"] = merged_data

        # Keep decoration budget separate from overall budget.
        event_data["decoration_budget"] = merged_data.get("budget")

        context.user_data["event_data"] = event_data

        history.append({
            "role": "user",
            "content": user_message
        })

        history.append({
            "role": "assistant",
            "content": result.get("reply", "")
        })

        context.user_data["decoration_history"] = history[-20:]

        # ---------------- SAVE TO GOOGLE SHEETS ----------------

        await asyncio.to_thread(
            save_decoration,
            merged_data,
            event_id,
            event_data
        )

        # ---------------- RESPONSE ----------------

        reply = result.get(
            "reply",
            "Your decoration details have been updated."
        )

        if ready_for_images:

            reply += (
                "\n\n"
                "✅ Decoration preferences collected!"
                "\n🎨 Ready for design recommendations."
            )

        await update.message.reply_text(reply)

        # ---------------- PIXABAY IMAGE RECOMMENDATIONS ----------------

        if ready_for_images:

            await send_decoration_photos(
                update,
                context,
                merged_data
            )

    except Exception as e:

        print("DECORATION AGENT ERROR:", str(e))

        await update.message.reply_text(
            "Sorry! I couldn't process your decoration request. "
            "Please try again."
        )
