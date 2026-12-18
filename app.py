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
    MentionSubstitutionObject,
    AllMentionTarget,
    ReplyMessageRequest
)
from linebot.v3.webhooks import MessageEvent, TextMessageContent, GroupSource, MemberJoinedEvent

CHANNEL_SECRET = os.environ["LINE_CHANNEL_SECRET"]
CHANNEL_ACCESS_TOKEN = os.environ["LINE_ACCESS_TOKEN"]
ADMIN_IDS = set(filter(None, os.environ.get("ADMIN_IDS", "").split(",")))
INVITE_LINK = os.environ.get("INVITE_LINK", "")

app = Flask(__name__)
handler = WebhookHandler(CHANNEL_SECRET)
config = Configuration(access_token=CHANNEL_ACCESS_TOKEN)

def get_member_ids(api, group_id):
    ids, token = [], None
    while True:
        res = api.get_group_member_ids(group_id, start=token)
        ids += res.member_ids
        token = res.next
        if not token:
            return ids

def name_of(api, group_id, uid):
    try:
        return api.get_group_member_profile(group_id, uid).display_name
    except:
        return uid[:6]

def reply(api, event, *msgs):
    api.reply_message(ReplyMessageRequest(
        reply_token=event.reply_token, messages=list(msgs)
    ))

@app.route("/callback", methods=["POST"])
def callback():
    sig = request.headers["X-Line-Signature"]
    body = request.get_data(as_text=True)
    try:
        handler.handle(body, sig)
    except InvalidSignatureError:
        abort(400)
    return "OK"

radar = {}

@handler.add(MessageEvent, message=TextMessageContent)
def on_message(event):
    if not isinstance(event.source, GroupSource):
        return
    
    gid = int(event.source.group_id)
    sender = event.source.user_id
    is_admin = sender in ADMIN_IDS

    with ApiClient(config) as client:
        api = MessagingApi(client)
        
        if gid in radar and event.message.text != "" and sender not in radar[gid]:
            radar[gid][sender] = name_of(api, gid, sender)
            return

        if event.message.text == "/radar" and is_admin:
            radar[gid] = {}
            reply(api, event, TextMessageV2(text="(الرادار نشط حالياً)", substitution={"everyone": MentionSubstitutionObject(mentionee=AllMentionTarget())}))
            return

        elif event.message.text == "/result" and is_admin:
            names = list(radar.get(gid, {}).values())
            reply(api, event, TextMessage(text="قائمة الحضور:\n" + "\n".join(names)))
            return

        elif event.message.text == "/myid":
            reply(api, event, TextMessage(text=sender))
            return

        elif event.message.text == "/all" and is_admin:
            reply(api, event, TextMessageV2(text="للجميع", substitution={"everyone": MentionSubstitutionObject(mentionee=AllMentionTarget())}))
            return

        elif event.message.text.startswith("/invite") and is_admin:
            reply(api, event, TextMessage(text=INVITE_LINK))
            return

        elif event.message.text == "/members" and is_admin:
            try:
                ids = get_member_ids(api, str(gid))
                lines = [f"★ {name_of(api, gid, u)}" for u in ids]
                reply(api, event, TextMessage(text=f"عدد الأعضاء: {len(ids)}\n" + "\n".join(lines)))
            except Exception:
                reply(api, event, TextMessage(text="خطأ في جلب الأعضاء."))
            return

        elif event.message.text == "/nonadmins" and is_admin:
            try:
                ids = get_member_ids(api, str(gid))
                others = [f"✦ {name_of(api, gid, u)}" for u in ids if u not in ADMIN_IDS]
                reply(api, event, TextMessage(text=f"الأعضاء العاديون:\n" + "\n".join(others)))
            except Exception:
                reply(api, event, TextMessage(text="خطأ في جلب البيانات."))
            return

        elif event.message.text == "/bye" and is_admin:
            reply(api, event, TextMessage(text="مع السلامة"))
            with ApiClient(config) as client:
                MessagingApi(client).leave_group(str(gid))
            return

@handler.add(MemberJoinedEvent)
def handle_member_joined(event):
    if isinstance(event.source, GroupSource):
        with ApiClient(config) as client:
            try:
                MessagingApi(client).leave_group(event.source.group_id)
            except:
                pass

if __name__ == "__main__":
    app.run(port=int(os.environ.get("PORT", 5000)))
