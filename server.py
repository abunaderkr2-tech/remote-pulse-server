import json
from fastapi import FastAPI, WebSocket, WebSocketDisconnect

app = FastAPI()

phones = {}
desktops = {}

@app.get("/")
def read_root():
    return {"status": "Remote Pulse Relay Server Active"}

@app.websocket("/ws/phone/{device_id}")
async def phone_websocket(websocket: WebSocket, device_id: str):
    await websocket.accept()
    # إلغاء قيود أحجام الصور كلياً
    websocket.max_size = None
    phones[device_id] = websocket

    if device_id in desktops:
        try:
            await desktops[device_id].send_text(json.dumps({
                "type": "STATUS_UPDATE",
                "message": "Phone Connected & Ready"
            }))
        except Exception:
            pass

    try:
        while True:
            data = await websocket.receive_text()
            if device_id in desktops:
                await desktops[device_id].send_text(data)
    except WebSocketDisconnect:
        if device_id in phones:
            del phones[device_id]
        if device_id in desktops:
            try:
                await desktops[device_id].send_text(json.dumps({
                    "type": "STATUS_UPDATE",
                    "message": "Phone Offline"
                }))
            except Exception:
                pass

@app.websocket("/ws/desktop/{device_id}")
async def desktop_websocket(websocket: WebSocket, device_id: str):
    await websocket.accept()
    websocket.max_size = None
    desktops[device_id] = websocket

    if device_id in phones:
        await websocket.send_text(json.dumps({
            "type": "STATUS_UPDATE",
            "message": "Phone Connected & Ready"
        }))

    try:
        while True:
            data = await websocket.receive_text()
            if device_id in phones:
                await phones[device_id].send_text(data)
    except WebSocketDisconnect:
        if device_id in desktops:
            del desktops[device_id]
