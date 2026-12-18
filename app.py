import os
from flask import Flask, request, abort
from linebot.v3 import WebhookHandler
from linebot.v3.exceptions import InvalidSignatureError
from linebot.v3.messaging import (
    Configuration, ApiClient, MessagingApi, ReplyMessageRequest,
    TextMessage, TextMessageV2, MentionSubstitutionObject,
    AllMentionTarget,
)
from linebot.v3.webhooks import (
    MessageEvent, TextMessageContent, MemberJoinedEvent, GroupSource,
)

CHANNEL_SECRET = os.environ["LINE_CHANNEL_SECRET"]
CHANNEL_TOKEN = os.environ["LINE_CHANNEL_ACCESS_TOKEN"]
ADMIN_IDS = set(filter(None, os.environ.get("ADMIN_IDS", "").split(",")))
INVITE_LINK = os.environ.get("INVITE_LINK", "لسه محطوش لينك")

app = Flask(__name__)
handler = WebhookHandler(CHANNEL_SECRET)
config = Configuration(access_token=CHANNEL_TOKEN)

radar = {}


def get_member_ids(api, group_id):
    ids, token = [], None
    while True:
        res = api.get_group_members_ids(group_id, start=token)
        ids += res.member_ids
        token = res.next
        if not token:
            return ids


def name_of(api, group_id, uid):
    try:
        return api.get_group_member_profile(group_id, uid).display_name
    except Exception:
        return uid[:6]


def reply(api, event, *msgs):
    api.reply_message(ReplyMessageRequest(
        reply_token=event.reply_token, messages=list(msgs)))


@app.route("/callback", methods=["POST"])
def callback():
    sig = request.headers.get("X-Line-Signature", "")
    try:
        handler.handle(request.get_data(as_text=True), sig)
    except InvalidSignatureError:
        abort(400)
    return "OK"


@handler.add(MemberJoinedEvent)
def on_join(event):
    if not isinstance(event.source, GroupSource):
        return
    gid = event.source.group_id
    with ApiClient(config) as client:
        api = MessagingApi(client)
        names = [name_of(api, gid, m.user_id) for m in event.joined.members]
        reply(api, event, TextMessage(
            text="👋 انضم للجروب: " + "، ".join(names)
            + "\nلو مش مرغوب فيه، الأدمن يطرده يدوي."))


@handler.add(MessageEvent, message=TextMessageContent)
def on_message(event):
    if not isinstance(event.source, GroupSource):
        return
    text = event.message.text.strip()
    gid = event.source.group_id
    sender = event.source.user_id
    is_admin = sender in ADMIN_IDS

    with ApiClient(config) as client:
        api = MessagingApi(client)

        if text.lower() == "hon" and is_admin:
            radar[gid] = set()
            reply(api, event, TextMessage(
                text="تم تشغيل الرادار ✅ اكتبوا أي حاجة عشان أسجل اسمكم"))
            return

        if text == "/radaroff" and is_admin:
            radar.pop(gid, None)
            reply(api, event, TextMessage(text="اتقفل الرادار"))
            return

        if gid in radar and not text.startswith("/") and sender not in radar[gid]:
            radar[gid].add(sender)
            reply(api, event, TextMessage(
                text=f"الحبيب موجود: {name_of(api, gid, sender)}"))
            return

        if not text.startswith("/"):
            return

        if text == "/myid":
            reply(api, event, TextMessage(text=f"الـ ID بتاعك:\n{sender}"))

        elif text == "/all":
            reply(api, event, TextMessageV2(
                text="{everyone} شوفوا الرسالة وردوا بأي حاجة 👀",
                substitution={"everyone": MentionSubstitutionObject(
                    mentionee=AllMentionTarget())},
            ))

        elif text == "/invite":
            reply(api, event, TextMessage(text=f"لينك الدعوة:\n{INVITE_LINK}"))

        elif text.startswith("/kick") and is_admin:
            mention = getattr(event.message, "mention", None)
            mentionees = (mention.mentionees if mention else []) or []
            ids = [m.user_id for m in mentionees if getattr(m, "user_id", None)]
            if not ids:
                reply(api, event, TextMessage(text="اكتب /kick وبعدها منشن للشخص."))
            else:
                names = [name_of(api, gid, u) for u in ids]
                reply(api, event, TextMessage(
                    text="⚠️ مطلوب طرد: " + "، ".join(names)
                    + "\nاللاين مش بتسمح للبوت بالطرد، اطرده يدوي من الجروب."))

        elif text == "/members" and is_admin:
            try:
                ids = get_member_ids(api, gid)
            except Exception:
                reply(api, event, TextMessage(
                    text="مقدرش أجيب قايمة الأعضاء (الميزة دي للحسابات الموثقة/البريميوم بس)."))
                return
            lines = [
                f"{'⭐' if u in ADMIN_IDS else '👤'} {name_of(api, gid, u)}"
                for u in ids
            ]
            reply(api, event, TextMessage(
                text=f"الأعضاء ({len(ids)}):\n" + "\n".join(lines[:100])))

        elif text == "/bye" and is_admin:
            reply(api, event, TextMessage(text="مع السلامة 👋"))
            api.leave_group(gid)

        elif text in ("/members", "/bye") or text.startswith("/kick"):
            reply(api, event, TextMessage(text="الأمر ده للأدمن بس."))


if __name__ == "__main__":
    app.run(port=int(os.environ.get("PORT", 5000)))
