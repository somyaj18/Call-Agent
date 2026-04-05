import os
import sys
import json
import base64
import asyncio
import aiohttp
import audioop
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Request, Response
import uvicorn
from dotenv import load_dotenv

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

load_dotenv()
DEEPGRAM_API_KEY = os.getenv("deepgram_api_key") or os.getenv("DEEPGRAM_API_KEY")
GROQ_API_KEY = os.getenv("groq_api_key") or os.getenv("GROQ_API_KEY")

if not DEEPGRAM_API_KEY:
    raise RuntimeError("Missing DEEPGRAM_API_KEY")
if not GROQ_API_KEY:
    raise RuntimeError("Missing GROQ_API_KEY")

app = FastAPI()

@app.api_route("/voice", methods=["GET", "POST"])
async def voice(request: Request):
    """
    Twilio webhook endpoint that returns TwiML instructions
    to connect the call to our WebSocket endpoint.
    """
    host = request.headers.get("host")
    ws_url = f"wss://{host}/media/agent"
    
    twiml = f"""<Response>
        <Connect>
            <Stream url="{ws_url}" /> 
        </Connect>
    </Response>"""
    return Response(content=twiml, media_type="text/xml")

@app.websocket("/media/agent")
async def media_agent(websocket: WebSocket):
    """
    Acts as a proxy between Twilio and Deepgram Voice Agent.
    """
    await websocket.accept()
    print("[agent] Twilio connected")
    
    # Connect to Deepgram Agent
    # Documented endpoint for Deepgram voice agent
    dg_url = "wss://agent.deepgram.com/v1/agent/converse"
    headers = {"Authorization": f"Token {DEEPGRAM_API_KEY}"}
    
    try:
        async with aiohttp.ClientSession() as session:
            async with session.ws_connect(dg_url, headers=headers) as dg_ws:
                print("[agent] Connected to Deepgram Voice Agent")
                
                # 1. Send configuration to Deepgram Agent
                settings = {
                    "type": "Settings",
                    "audio": {
                        "input": {
                            "encoding": "linear16",
                            "sample_rate": 16000
                        },
                        "output": {
                            "encoding": "linear16",
                            "sample_rate": 16000,
                            "container": "none"
                        }
                    },
                    "agent": {
                        "listen": {
                            "provider": {
                                "type": "deepgram",
                                "model": "flux-general-en"
                            }
                        },
                        "think": {
                            "provider": {
                                "type": "open_ai",
                                "model": "llama-3.1-8b-instant"
                            },
                            "endpoint": {
                                "url": "https://api.groq.com/openai/v1/chat/completions",
                                "headers": {
                                    "Authorization": f"Bearer {GROQ_API_KEY}"
                                }
                            },
                            "prompt": "You are a helpful voice assistant. Speak naturally. Do not use any markdown, bolding, asterisks, or formatting. Provide only plain text responses suitable for speech. Be concise."
                        },
                        "speak": {
                            "provider": {
                                "type": "deepgram",
                                "model": "aura-2-thalia-en"
                            }
                        }
                    }
                }
                await dg_ws.send_str(json.dumps(settings))
                print("[agent] Sent configuration to Deepgram")
                
                stream_sid = None

                async def receive_from_twilio():
                    nonlocal stream_sid
                    try:
                        while True:
                            data = await websocket.receive_text()
                            msg = json.loads(data)
                            event = msg.get("event")
                            
                            if event == "start":
                                stream_sid = msg.get("start", {}).get("streamSid")
                                print(f"[agent] Stream started: {stream_sid}")
                            elif event == "media":
                                payload_b64 = msg.get("media", {}).get("payload")
                                if payload_b64:
                                    # Convert mulaw 8k -> linear16 16k
                                    mulaw_audio = base64.b64decode(payload_b64)
                                    pcm_audio = audioop.ulaw2lin(mulaw_audio, 2)
                                    pcm_16k = audioop.ratecv(pcm_audio, 2, 1, 8000, 16000, None)[0]
                                    await dg_ws.send_bytes(pcm_16k)
                            elif event == "stop":
                                print("[agent] Stream stopped event from Twilio")
                                break
                    except WebSocketDisconnect:
                        print("[agent] Twilio disconnected (WebSocketDisconnect)")
                    except Exception as e:
                        print(f"[agent] Twilio receive error: {e}")
                    finally:
                        print("[agent] Closing Deepgram connection as Twilio loop ended")
                        await dg_ws.close()

                async def receive_from_deepgram():
                    try:
                        async for dg_msg in dg_ws:
                            if dg_msg.type == aiohttp.WSMsgType.TEXT:
                                data = json.loads(dg_msg.data)
                                msg_type = data.get('type')
                                print(f"[agent] Event from Deepgram: {msg_type}")
                                
                                if msg_type == "UserStartedSpeaking":
                                    if stream_sid:
                                        print("[agent] Interruption detected! Clearing Twilio buffer.")
                                        # 1. Clear Twilio's audio buffer
                                        clear_msg = {
                                            "event": "clear",
                                            "streamSid": stream_sid
                                        }
                                        await websocket.send_text(json.dumps(clear_msg))
                                
                                if msg_type == "ConversationText":
                                    role = data.get("role")
                                    content = data.get("content", "").lower()
                                    if role == "user":
                                        print(f"[agent] User said: {content}")
                                        # Only end the call if the user explicitly says bye
                                        if any(word in content for word in ["bye", "goodbye", "by"]):
                                            print("[agent] 'Bye' detected! Ending call.")
                                            await dg_ws.close()
                                            await websocket.close()
                                            break
                                
                                if msg_type == "Error":
                                    print(f"[agent] Deepgram Error Detail: {json.dumps(data, indent=2)}")
                            elif dg_msg.type == aiohttp.WSMsgType.BINARY:
                                # Forward audio to Twilio
                                if stream_sid:
                                    pcm_16k = dg_msg.data
                                    pcm_8k = audioop.ratecv(pcm_16k, 2, 1, 16000, 8000, None)[0]
                                    mulaw_audio = audioop.lin2ulaw(pcm_8k, 2)
                                    payload_b64 = base64.b64encode(mulaw_audio).decode("utf-8")
                                    twilio_msg = {
                                        "event": "media",
                                        "streamSid": stream_sid,
                                        "media": {"payload": payload_b64}
                                    }
                                    await websocket.send_text(json.dumps(twilio_msg))
                            elif dg_msg.type == aiohttp.WSMsgType.CLOSED:
                                print("[agent] Deepgram connection closed by server (CLOSE)")
                                break
                            elif dg_msg.type == aiohttp.WSMsgType.ERROR:
                                print("[agent] Deepgram connection error (ERROR)")
                                break
                    except Exception as e:
                        print(f"[agent] Deepgram receive error: {e}")
                    finally:
                        print("[agent] Deepgram receive loop ended - bot will stop talking")

                await asyncio.gather(
                    receive_from_twilio(),
                    receive_from_deepgram()
                )

    except Exception as e:
         print(f"[agent] Error connecting to Deepgram: {e}")

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
