# Twilio Voice Agent Server

A FastAPI-based websocket server that proxies live Twilio voice calls to the Deepgram Voice Agent via WebSockets. It acts as an intermediary, converting audio formats and multiplexing the streams to ensure real-time, low-latency AI conversations.

## Architecture

1. **Twilio Webhook:** Twilio receives an inbound/outbound call and sends an HTTP POST request to the `/voice` endpoint.
2. **WebSocket Upgrade:** The server responds with TwiML, instructing Twilio to connect via WebSocket to `/media/agent`.
3. **Deepgram Proxy:** The server simultaneously opens a connection to the Deepgram Voice Agent (`wss://agent.deepgram.com/v1/agent/converse`).
4. **Audio Conversion:** Twilio streams `mulaw` audio (8kHz), which the server processes into `linear16` PCM (16kHz) as required by Deepgram, and vice versa. It bridges the conversations instantly.

## Requirements

The project uses Python and specifically these libraries:
- `fastapi`
- `uvicorn`
- `twilio`
- `websockets`
- `python-dotenv`

## Setup Instructions

### 1. Configure the Virtual Environment
Create and activate your virtual environment, then install dependencies:
```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements_agent.txt
```

### 2. Environment Variables
Create a root-level `.env` file containing the following API keys:
```properties
TWILIO_ACCOUNT_SID=your_twilio_sid
TWILIO_AUTH_TOKEN=your_twilio_auth_token
TWILIO_PHONE_NUMBER=your_twilio_number
DEEPGRAM_API_KEY=your_deepgram_api_key
GROQ_API_KEY=your_groq_api_key
```
*(Optionally include the target testing phone number if you use `make_call.py`)*

### 3. Exposing Your Local Server
As Twilio requires a public URL to communicate with your agent, start `ngrok`:
```bash
ngrok http 8000
```

### 4. Start the Application
Run the FastAPI websocket server:
```bash
python voice_agent_server.py
```

### 5. Triggering a Test Call
Use the test script to initiate an automated outbound call via Twilio:
```bash
python make_call.py
```
Twilio will ring the destination number. Upon answering, the streaming connection is made, and the Deepgram/Groq AI voice agent will initiate the dialog.
