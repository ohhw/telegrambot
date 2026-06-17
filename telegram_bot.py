import asyncio
from telegram import Update
from telegram.error import BadRequest
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes
import ollama

# ----------------------------------------
# [설정] 발급받은 봇 토큰을 입력하세요
# ----------------------------------------
TOKEN = "Your Token"
MODEL_NAME = "gemma4:26b"

# ==========================================
# 1. /start 명령어 핸들러
# ==========================================
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        f"🚀 로컬 멀티모달 에이전트 ({MODEL_NAME}) 가동 준비 완료!\n\n"
        "텍스트 질문이나 이미지를 보내주시면 실시간으로 답변을 스트리밍합니다."
    )

# ==========================================
# 2. 공통 스트리밍 처리 함수 (텍스트/이미지 겸용)
# ==========================================
# 추론 근거: 텔레그램 API의 'Message is not modified' 에러를 방지하고,
# 텍스트와 이미지 요청 모두 동일한 속도감을 제공하기 위해 공통 모듈화 적용
async def stream_response(reply_message, stream_generator):
    full_response = ""
    update_count = 0
    last_sent_text = reply_message.text

    for chunk in stream_generator:
        word = chunk['message']['content']
        
        # Ollama가 빈 데이터를 보낼 경우 무시
        if not word:
            continue
            
        full_response += word
        update_count += 1
        
        # 15번째 청크마다 텔레그램 화면 갱신 (API 차단 방지 및 타이핑 효과)
        if update_count % 15 == 0:
            new_text = full_response + " ✍️"
            
            # 이전 텍스트와 명확히 다를 때만 업데이트 시도
            if new_text != last_sent_text:
                try:
                    await reply_message.edit_text(new_text)
                    last_sent_text = new_text
                except BadRequest as e:
                    if "Message is not modified" in str(e):
                        pass
                    else:
                        raise e
                await asyncio.sleep(0.1)

    # 스트리밍 완료 후 연필 아이콘을 제거한 최종 텍스트로 업데이트
    if full_response and full_response != last_sent_text:
        try:
            await reply_message.edit_text(full_response)
        except BadRequest as e:
            if "Message is not modified" in str(e):
                pass
            else:
                raise e

# ==========================================
# 3. 텍스트 메시지 핸들러
# ==========================================
async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_message = update.message.text
    reply_message = await update.message.reply_text("🤔 생각 중...")

    try:
        # Ollama 텍스트 스트리밍 요청
        stream = ollama.chat(
            model=MODEL_NAME, 
            messages=[{'role': 'user', 'content': user_message}],
            stream=True 
        )
        await stream_response(reply_message, stream)
    except Exception as e:
        await reply_message.edit_text(f"❌ 텍스트 처리 중 에러가 발생했습니다: {str(e)}")

# ==========================================
# 4. 이미지(멀티모달) 메시지 핸들러
# ==========================================
async def handle_image(update: Update, context: ContextTypes.DEFAULT_TYPE):
    reply_message = await update.message.reply_text("🖼️ 이미지를 스캔하고 있습니다...")
    
    try:
        # 텔레그램에서 전송된 이미지 중 가장 고해상도 버전 추출
        photo = update.message.photo[-1]
        photo_file = await photo.get_file()
        
        # 메모리 상에서 이미지를 바이트 배열로 다운로드
        image_bytes = await photo_file.download_as_bytearray()
        
        # 캡션(설명)이 있으면 프롬프트로 사용, 없으면 기본 지시어 할당
        prompt = update.message.caption if update.message.caption else "이 이미지에 대해 자세히 설명해 줘."

        # Ollama 멀티모달 스트리밍 요청
        stream = ollama.chat(
            model=MODEL_NAME, 
            messages=[{
                'role': 'user',
                'content': prompt,
                'images': [bytes(image_bytes)]
            }],
            stream=True
        )
        await stream_response(reply_message, stream)
    except Exception as e:
        await reply_message.edit_text(f"❌ 이미지 분석 중 에러가 발생했습니다: {str(e)}")

# ==========================================
# 5. 메인 실행 블록
# ==========================================
def main():
    application = Application.builder().token(TOKEN).build()

    # 핸들러 등록
    application.add_handler(CommandHandler("start", start))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))
    application.add_handler(MessageHandler(filters.PHOTO, handle_image))

    print(f"🚀 {MODEL_NAME} 기반 만능 텔레그램 에이전트 구동 시작!")
    application.run_polling()

if __name__ == '__main__':
    main()
