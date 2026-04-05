import os
from dotenv import load_dotenv
from twilio.rest import Client


load_dotenv()

account_sid = os.getenv("twilio_account_sid") or os.getenv("TWILIO_ACCOUNT_SID")
auth_token = os.getenv("twilio_auth_token") or os.getenv("TWILIO_AUTH_TOKEN")
from_number = os.getenv("twilio_phone_number") or os.getenv("TWILIO_PHONE_NUMBER")
to_number = os.getenv("to_phone_number") or os.getenv("TO_PHONE_NUMBER")
voice_url = os.getenv("webhook_url") or os.getenv("WEBHOOK_URL")

if not account_sid or not auth_token:
    raise RuntimeError("Missing twilio_account_sid / twilio_auth_token in .env")
if not from_number:
    raise RuntimeError("Missing twilio_phone_number in .env")
if not to_number:
    raise RuntimeError("Missing to_phone_number in .env")
if not voice_url:
    raise RuntimeError("Missing webhook_url in .env")

client = Client(account_sid, auth_token)

call = client.calls.create(
    to=to_number,
    from_=from_number,
    url=voice_url,
)

print(call.sid)
