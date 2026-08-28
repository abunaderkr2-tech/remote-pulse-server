import asyncio
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
import uvicorn

app = FastAPI(title="Remote Pulse Relay Server")

# تخزين الأجهزة والبرامج المتصلة
# Structure: { "device_id": { "phone": websocket, "desktop": websocket } }
connections = {}

@app.websocket("/ws/{client_type}/{device_id}")
async def websocket_endpoint(websocket: WebSocket, client_type: str, device_id: str):
    await websocket.accept()
    
    # تهيئة السجل للجهاز
    if device_id not in connections:
        connections[device_id] = {"phone": None, "desktop": None}
    
    # تسجيل الاتصال حسب نوعه (phone أو desktop)
    connections[device_id][client_type] = websocket
    print(f"✅ تم اتصال [{client_type}] للجهاز ID: {device_id}")

    try:
        while True:
            # استقبال البيانات/الأوامر
            data = await websocket.receive_text()
            
            # توجيه الرسالة للطرف الآخر
            target_type = "phone" if client_type == "desktop" else "desktop"
            target_ws = connections[device_id].get(target_type)
            
            if target_ws:
                await target_ws.send_text(data)
                print(f"➡️ تم نقل بيانات من [{client_type}] إلى [{target_type}]")
            else:
                print(f"⚠️ الطرف الآخر [{target_type}] غير متصل حالياً.")

    except WebSocketDisconnect:
        connections[device_id][client_type] = None
        print(f"❌ انقطع اتصال [{client_type}] للجهاز ID: {device_id}")

if __name__ == "__main__":
    # تشغيل الخادم على المنفذ 8000
    uvicorn.run(app, host="0.0.0.0", port=8000)