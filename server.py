import os
import json
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, UploadFile, File, HTTPException
from fastapi.staticfiles import StaticFiles

app = FastAPI(title="Remote Pulse Cloud Server")

# مجلد حفظ الملفات المرفوعة مؤقتاً على السيرفر
UPLOAD_DIR = "uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)

# إتاحة الوصول للملفات عبر رابط مباشر
app.mount("/files", StaticFiles(directory=UPLOAD_DIR), name="files")

# تخزين الاتصالات النشطة
phone_connections: dict[str, WebSocket] = {}
desktop_connections: dict[str, WebSocket] = {}

@app.websocket("/ws/phone/{device_id}")
async def websocket_phone_endpoint(websocket: WebSocket, device_id: str):
    await websocket.accept()
    phone_connections[device_id] = websocket
    print(f"📱 Phone connected: {device_id}")
    
    # إبلاغ اللابتوب بتصل الجوال
    if device_id in desktop_connections:
        await desktop_connections[device_id].send_json({
            "type": "STATUS",
            "msg": "Phone Connected & Ready"
        })

    try:
        while True:
            data = await websocket.receive_text()
            # إمكانية استقبال رسائل من الجوال وتحويلها للابتوب
            if device_id in desktop_connections:
                await desktop_connections[device_id].send_text(data)
    except WebSocketDisconnect:
        print(f"📱 Phone disconnected: {device_id}")
        phone_connections.pop(device_id, None)
        if device_id in desktop_connections:
            await desktop_connections[device_id].send_json({
                "type": "STATUS",
                "msg": "Phone Disconnected"
            })

@app.websocket("/ws/desktop/{device_id}")
async def websocket_desktop_endpoint(websocket: WebSocket, device_id: str):
    await websocket.accept()
    desktop_connections[device_id] = websocket
    print(f"💻 Desktop connected for device: {device_id}")

    # إبلاغ اللابتوب بحالة الجوال عند الاتصال
    phone_status = "Phone Connected & Ready" if device_id in phone_connections else "Phone Offline"
    await websocket.send_json({"type": "STATUS", "msg": phone_status})

    try:
        while True:
            data = await websocket.receive_text()
            # توجيه أوامر اللابتوب إلى الجوال مباشرة
            if device_id in phone_connections:
                await phone_connections[device_id].send_text(data)
            else:
                await websocket.send_json({
                    "type": "STATUS",
                    "msg": "Cannot send command: Phone is Offline"
                })
    except WebSocketDisconnect:
        print(f"💻 Desktop disconnected for device: {device_id}")
        desktop_connections.pop(device_id, None)

@app.post("/upload/{device_id}")
async def upload_file(device_id: str, file: UploadFile = File(...)):
    """استقبال الصور من الجوال وتنبيه اللابتوب فوراً"""
    try:
        file_path = os.path.join(UPLOAD_DIR, file.filename)
        with open(file_path, "wb") as f:
            content = await file.read()
            f.write(content)

        # رابط الصورة المباشر من السيرفر
        file_url = f"https://remote-pulse-server.onrender.com/files/{file.filename}"

        # تنبيه اللابتوب بالصورة الجديدة
        if device_id in desktop_connections:
            await desktop_connections[device_id].send_json({
                "type": "NEW_IMAGE",
                "file_name": file.filename,
                "file_url": file_url
            })

        return {"status": "success", "file_url": file_url}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
