import os
from typing import Dict
from fastapi import FastAPI, File, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

app = FastAPI()

# مجلد حفظ الصور على السيرفر
UPLOAD_DIR = "uploaded_files"
os.makedirs(UPLOAD_DIR, exist_ok=True)
app.mount("/files", StaticFiles(directory=UPLOAD_DIR), name="files")

active_connections: Dict[str, Dict[str, WebSocket]] = {}


@app.get("/")
def read_root():
    return {"status": "Remote Pulse Image Server Running"}


@app.websocket("/ws/{client_type}/{device_id}")
async def websocket_endpoint(
    websocket: WebSocket, client_type: str, device_id: str
):
    await websocket.accept()
    if device_id not in active_connections:
        active_connections[device_id] = {}

    active_connections[device_id][client_type] = websocket

    # إشعار الطرف الآخر بحالة الاتصال
    other_type = "phone" if client_type == "desktop" else "desktop"
    if other_type in active_connections[device_id]:
        await active_connections[device_id][other_type].send_json(
            {"type": "STATUS", "msg": f"{client_type} متصل الآن"}
        )

    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        if client_type in active_connections.get(device_id, {}):
            del active_connections[device_id][client_type]
        if other_type in active_connections.get(device_id, {}):
            await active_connections[device_id][other_type].send_json(
                {"type": "STATUS", "msg": f"انقطع اتصال {client_type}"}
            )


@app.post("/upload/{device_id}")
async def upload_file(device_id: str, file: UploadFile = File(...)):
    """مسار يستقبله الجوال لرفع الصورة"""
    file_path = os.path.join(UPLOAD_DIR, file.filename)
    with open(file_path, "wb") as f:
        content = await file.read()
        f.write(content)

    # إرسال إشعار فوري للابتوب برابط الصورة
    if (
        device_id in active_connections
        and "desktop" in active_connections[device_id]
    ):
        file_url = (
            f"https://remote-pulse-server.onrender.com/files/{file.filename}"
        )
        await active_connections[device_id]["desktop"].send_json(
            {
                "type": "NEW_IMAGE",
                "file_name": file.filename,
                "file_url": file_url,
            }
        )

    return {"status": "success", "filename": file.filename}
