import os
from flask import Flask, request, abort
from linebot.v3 import WebhookHandler
from linebot.v3.exceptions import InvalidSignatureError
from linebot.v3.messaging import (
    Configuration,
    ApiClient,
    MessagingApi,
    TextMessage,
    TextMessageV2,
    ReplyMessageRequest
)
from linebot.v3.webhooks import MessageEvent, TextMessageContent, GroupSource, MemberJoinedEvent

app = Flask(__name__)

# إعداد المتغيرات من البيئة
CHANNEL_SECRET = os.environ["LINE_CHANNEL_SECRET"]
CHANNEL_ACCESS_TOKEN = os.environ["LINE_ACCESS_TOKEN"]
ADMIN_IDS = set(filter(None, os.environ.get("ADMIN_IDS", "").split(",")))

configuration = Configuration(access_token=CHANNEL_ACCESS_TOKEN)
handler = WebhookHandler(CHANNEL_SECRET)

def is_admin(user_id):
    return user_id in ADMIN_IDS

def get_member_ids(group_id, start_token=None):
    with ApiClient(configuration) as api_client:
        line_bot_api = MessagingApi(api_client)
        if start_token:
            res = line_bot_api.get_group_member_ids(group_id, start=start_token)
        else:
            res = line_bot_api.get_group_member_ids(group_id)
        
        ids = res.member_ids
        if res.next:
            ids.extend(get_member_ids(group_id, start_token=res.next))
        return ids

def name_of(api, gid, uid):
    try:
        res = api.get_group_member_profile(gid, uid)
        return res.display_name
    except Exception:
        return "غير معروف"

@app.route("/callback", methods=['POST'])
def callback():
    signature = request.headers['X-Line-Signature']
    body = request.get_data(as_text=True)

    try:
        handler.handle(body, signature)
    except InvalidSignatureError:
        abort(400)

    return 'OK'

@handler.add(MessageEvent, message=TextMessageContent)
def handle_message(event):
    if not isinstance(event.source, GroupSource):
        return

    text = event.message.text.strip()
    sender = event.source.user_id
    gid = event.source.group_id

    if text.startswith("/radar") and is_admin(sender):
        with ApiClient(configuration) as api_client:
            api = MessagingApi(api_client)
            ids = get_member_ids(api, str(gid))
            lines = [f"{name_of(api, gid, u)}" for u in ids if u not in ADMIN_IDS]
            reply = "قائمة الأعضاء العاديين:\n" + "\n".join(lines)
            api.reply_message(ReplyMessageRequest(
                replyToken=event.reply_token,
                messages=[TextMessageV2(text=reply)]
            ))
        return

@handler.add(MemberJoinedEvent)
def handle_member_joined(event):
    if isinstance(event.source, GroupSource):
        with ApiClient(configuration) as config:
            line_bot_api = MessagingApi(config)
            line_bot_api.leave_group(event.source.group_id)

if __name__ == "__main__":
    app.run(port=int(os.environ.get("PORT", 5000)))
