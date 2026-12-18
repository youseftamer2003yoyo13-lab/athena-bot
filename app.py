import os
from flask import Flask, request, abort
from linebot.v3 import WebhookHandler
from linebot.v3.exceptions import InvalidSignatureError
from linebot.v3.messaging import (
    Configuration, ApiClient, MessagingApi, ReplyMessageRequest,
    TextMessage, TextMessageV2, MentionSubstitutionObject,
    AllMentionTarget,
)
​from linebot.v3.webhooks import MessageEvent, TextMessageContent, GroupSource, MemberJoinedEvent

CHANNEL_SECRET = os.environ["LINE_CHANNEL_SECRET"]
CHANNEL_TOKEN = os.environ["LINE_CHANNEL_ACCESS_TOKEN"]
ADMIN_IDS = set(filter(None, os.environ.get("ADMIN_IDS", "").split(",")))
INVITE_LINK = os.environ.get("INVITE_LINK", "لسه محطوش لينك")

app = Flask(__name__)
handler = WebhookHandler(CHANNEL_SECRET)
config = Configuration(access_token=CHANNEL_TOKEN)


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


@handler.add(MessageEvent, message=TextMessageContent)
def on_message(event):
    if not isinstance(event.source, GroupSource):
        returnradar = {}  # group_id -> {user_id: name}

# جوه on_message، قبل سطر: if not text.startswith("/"): return
if gid in radar and text == "." and sender not in radar[gid]:
    with ApiClient(config) as client:
        api = MessagingApi(client)
        radar[gid][sender] = name_of(api, gid, sender)
    return

# وضيف دول مع باقي الأوامر:
elif text == "/radar" and is_admin:
    radar[gid] = {}
    reply(api, event, TextMessageV2(
        text="{everyone} تم تشغيل الرادار، ابعتوا نقطة (.) لو شفتوا الرسالة",
        substitution={"everyone": MentionSubstitutionObject(
            mentionee=AllMentionTarget())}))

elif text == "/result" and is_admin:
    names = list(radar.get(gid, {}).values())
    reply(api, event, TextMessage(
        text=("الي شافوا:\n" + "\n".join(names)) if names else "لسه محدش رد"))
    text = event.message.text.strip()
    if not text.startswith("/"):
        return

    gid = event.source.group_id
    sender = event.source.user_id
    is_admin = sender in ADMIN_IDS

    with ApiClient(config) as client:
        api = MessagingApi(client)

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

        elif text == "/nonadmins" and is_admin:
            try:
                ids = get_member_ids(api, gid)
            except Exception:
                reply(api, event, TextMessage(
                    text="مقدرش أجيب قايمة الأعضاء (الميزة دي للحسابات الموثقة/البريميوم بس)."))
                return
            others = [u for u in ids if u not in ADMIN_IDS]
            lines = [f"• {name_of(api, gid, u)}" for u in others]
            reply(api, event, TextMessage(
                text="مش أدمن (اطردهم يدوي من الجروب):\n" + "\n".join(lines[:100])))

        elif text == "/bye" and is_admin:
            reply(api, event, TextMessage(text="مع السلامة 👋"))
            api.leave_group(gid)

        elif text in ("/members", "/nonadmins", "/bye"):
            reply(api, event, TextMessage(text="الأمر ده للأدمن بس."))

@handler.add(MemberJoinedEvent)
def handle_member_joined(event):
    for member in event.joined.members:
        try:
            line_bot_api.leave_group(event.source.group_id)
        except:
            pass


if __name__ == "__main__":
    app.run(port=int(os.environ.get("PORT", 5000)))
