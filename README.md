# Call-Agent — Real-Time AI Voice Calling Agent

Built by [Somya Jain](https://github.com/somyaj18), AI/ML Engineer.

A prototype real-time AI voice calling agent: a FastAPI WebSocket server that proxies live Twilio voice calls to a voice-agent service, converting audio formats and multiplexing the streams for low-latency AI conversations.

## Features

- Inbound/outbound Twilio calls handled via webhook + TwiML
- Bidirectional WebSocket audio streaming
- Real-time audio conversion between Twilio `mulaw` (8 kHz) and `linear16` PCM (16 kHz)
- Speech-to-text, LLM reasoning and text-to-speech in a single streaming loop

## Architecture

1. **Twilio webhook:** Twilio receives an inbound/outbound call and sends an HTTP POST request to the `/voice` endpoint.
2. **WebSocket upgrade:** The server responds with TwiML, instructing Twilio to connect via WebSocket to `/media/agent`.
3. **Voice-agent proxy:** The server simultaneously opens a connection to the voice-agent service (`wss://agent.deepgram.com/v1/agent/converse`).
4. **Audio conversion:** Twilio streams `mulaw` audio (8 kHz), which the server processes into `linear16` PCM (16 kHz) as required by the agent, and vice versa. It handles audio format conversion and multiplexing to ensure seamless conversation.

## Tech stack

- Python, FastAPI, WebSockets
- Twilio (telephony)
- Streaming speech-to-text / text-to-speech voice agent

## Setup

1. Install dependencies:

   ```bash
   pip install -r requirements_agent.txt
   ```

2. Configure environment variables in a `.env` file:

   ```ini
   DEEPGRAM_API_KEY=your_deepgram_api_key
   TWILIO_ACCOUNT_SID=your_twilio_account_sid
   TWILIO_AUTH_TOKEN=your_twilio_auth_token
   TWILIO_PHONE_NUMBER=+1...
   PORT=8000
   ```

3. Run the server:

   ```bash
   python voice_agent_server.py
   ```

   The server runs on `http://localhost:8000` (or the configured port).

4. Expose the server publicly (e.g. with ngrok) and point your Twilio phone number's voice webhook to `https://<your-domain>/voice`.

5. Place a test call with `make_call.py`.

## Endpoints

- `POST /voice` — Twilio webhook returning TwiML
- `WS /media/agent` — Twilio media stream WebSocket
- `GET /health` — health check

## Author

**Somya Jain** — AI/ML Engineer · [GitHub](https://github.com/somyaj18) · [LinkedIn](https://www.linkedin.com/in/somya-jain-142630250/)
