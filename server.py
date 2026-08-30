import json
import uvicorn
from fastapi import FastAPI, WebSocket, WebSocketDisconnect

app = FastAPI(title="Remote Pulse Relay Server")

# تخزين اتصالات WebSocket لكل جهاز
phone_connections: dict[str, WebSocket] = {}
desktop_connections: dict[str, WebSocket] = {}


@app.websocket("/ws/phone/{device_id}")
async def websocket_phone_endpoint(websocket: WebSocket, device_id: str):
  await websocket.accept()
  phone_connections[device_id] = websocket
  print(f"📱 Phone connected: {device_id}")

  # إبلاغ تطبيق اللابتوب عند اتصال الجوال
  if device_id in desktop_connections:
    await desktop_connections[device_id].send_json(
        {"type": "STATUS", "msg": "Phone Connected & Ready"}
    )

  try:
    while True:
      data_text = await websocket.receive_text()
      # إرسال بيانات الصور مباشرة من الجوال إلى اللابتوب
      if device_id in desktop_connections:
        await desktop_connections[device_id].send_text(data_text)
  except WebSocketDisconnect:
    print(f"📱 Phone disconnected: {device_id}")
    phone_connections.pop(device_id, None)
    if device_id in desktop_connections:
      await desktop_connections[device_id].send_json(
          {"type": "STATUS", "msg": "Phone Disconnected"}
      )


@app.websocket("/ws/desktop/{device_id}")
async def websocket_desktop_endpoint(websocket: WebSocket, device_id: str):
  await websocket.accept()
  desktop_connections[device_id] = websocket
  print(f"💻 Desktop connected for device: {device_id}")

  phone_status = (
      "Phone Connected & Ready"
      if device_id in phone_connections
      else "Phone Offline"
  )
  await websocket.send_json({"type": "STATUS", "msg": phone_status})

  try:
    while True:
      data_text = await websocket.receive_text()
      # تمرير الأوامر من اللابتوب للجوال
      if device_id in phone_connections:
        await phone_connections[device_id].send_text(data_text)
      else:
        await websocket.send_json(
            {"type": "STATUS", "msg": "Cannot send command: Phone is Offline"}
        )
  except WebSocketDisconnect:
    print(f"💻 Desktop disconnected for device: {device_id}")
    desktop_connections.pop(device_id, None)


if __name__ == "__main__":
  uvicorn.run(app, host="0.0.0.0", port=8000)
