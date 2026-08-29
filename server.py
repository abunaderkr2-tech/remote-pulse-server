import os
from typing import Dict
from fastapi import FastAPI, File, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

app = FastAPI()

# مجلد حفظ الملفات المرفوعة مؤقتاً
UPLOAD_DIR = "uploaded_files"
os.makedirs(UPLOAD_DIR, exist_ok=True)

# إدارة الاتصالات النشطة
active_connections: Dict[str, Dict[str, WebSocket]] = {}


@app.get("/")
def read_root():
    return {"status": "Remote Pulse Server Running"}


@app.websocket("/ws/{client_type}/{device_id}")
async def websocket_endpoint(
    websocket: WebSocket, client_type: str, device_id: str
):
    await websocket.accept()

    if device_id not in active_connections:
        active_connections[device_id] = {}

    active_connections[device_id][client_type] = websocket
    print(f"✅ تم اتصال [{client_type}] للجهاز ID: {device_id}")

    # إبلاغ الطرف الآخر عند الاتصال
    other_type = "phone" if client_type == "desktop" else "desktop"
    if other_type in active_connections[device_id]:
        await active_connections[device_id][other_type].send_json(
            {"type": "STATUS", "msg": "الجوال متصل بالشبكة وجاهز"}
        )

    try:
        while True:
            data = await websocket.receive_text()
            # توجيه الرسائل بين اللابتوب والجوال
            if other_type in active_connections[device_id]:
                await active_connections[device_id][other_type].send_text(
                    data
                )
    except WebSocketDisconnect:
        print(f"❌ انقطع اتصال [{client_type}] للجهاز ID: {device_id}")
        if client_type in active_connections.get(device_id, {}):
            del active_connections[device_id][client_type]
        if other_type in active_connections.get(device_id, {}):
            await active_connections[device_id][other_type].send_json(
                {"type": "STATUS", "msg": "انقطع اتصال الجوال"}
            )


@app.post("/upload/{device_id}")
async def upload_file(device_id: str, file: UploadFile = File(...)):
    """مسار يستقبله الجوال لرفع الملفات إلى السيرفر السحابي"""
    file_path = os.path.join(UPLOAD_DIR, file.filename)
    with open(file_path, "wb") as f:
        content = await file.read()
        f.write(content)

    # إشعارات للابتوب بوجود ملف جاهز للتنزيل
    if (
        device_id in active_connections
        and "desktop" in active_connections[device_id]
    ):
        file_url = f"https://remote-pulse-server.onrender.com/files/{file.filename}"
        await active_connections[device_id]["desktop"].send_json(
            {
                "type": "FILE_DOWNLOAD_READY",
                "file_name": file.filename,
                "file_url": file_url,
            }
        )

    return {"status": "success", "filename": file.filename}


@app.get("/files/{filename}")
async def get_file(filename: str):
    """مسار يستدعيه اللابتوب لتنزيل الملف الحقيقي"""
    file_path = os.path.join(UPLOAD_DIR, filename)
    if os.path.exists(file_path):
        return FileResponse(file_path)
    return {"error": "File not found"}
