"""邮箱关联（Lab1 能力二）：QQ 邮箱 IMAP 收信 + SMTP 发信 + 草稿。

关键安全点（对齐课程里"保守"原则）：
- 重复检查不重复处理同一封邮件（用 seen UID 去重）。
- 发送前必须用户确认最终版草稿。
"""
import email
import imaplib
import json
import smtplib
from email.header import decode_header
from email.mime.text import MIMEText
from email.utils import parseaddr
from pathlib import Path

from assistant.core import config


class MailClient:
    def __init__(self):
        self.account = config.get_mail_account()
        self.auth_code = config.get_mail_auth_code()
        self.seen_file = config.data_dir() / "mail" / "seen_uids.json"
        self.seen = self._load_seen()

    # ---------- seen 去重 ----------
    def _load_seen(self) -> set:
        if self.seen_file.exists():
            return set(json.loads(self.seen_file.read_text(encoding="utf-8")))
        return set()

    def _save_seen(self):
        self.seen_file.parent.mkdir(parents=True, exist_ok=True)
        self.seen_file.write_text(json.dumps(list(self.seen)), encoding="utf-8")

    # ---------- IMAP 收信 ----------
    def _connect_imap(self):
        M = imaplib.IMAP4_SSL(config.mail_cfg()["imap_host"], config.mail_cfg()["imap_port"])
        M.login(self.account, self.auth_code)
        M.select("INBOX")
        return M

    def fetch_new(self, limit: int = 10) -> list[dict]:
        """拉取未处理的邮件，返回 [{uid, sender, subject, date, body}]。"""
        M = self._connect_imap()
        try:
            typ, data = M.search(None, "ALL")
            if typ != "OK":
                return []
            ids = data[0].split()
            new = []
            for uid in reversed(ids[-limit:]):
                uid_str = uid.decode()
                if uid_str in self.seen:
                    continue
                msg = self._fetch_one(M, uid)
                if msg:
                    msg["uid"] = uid_str
                    new.append(msg)
            M.logout()
            return new
        finally:
            try:
                M.logout()
            except Exception:
                pass

    def _fetch_one(self, M, uid) -> dict | None:
        typ, data = M.fetch(uid, "(RFC822)")
        if typ != "OK" or not data or not data[0]:
            return None
        raw = data[0][1]
        msg = email.message_from_bytes(raw)
        sender = parseaddr(self._decode(msg["From"]))[1]
        subject = self._decode(msg["Subject"])
        date = msg["Date"]
        body = self._extract_body(msg)
        return {"sender": sender, "subject": subject, "date": date, "body": body}

    @staticmethod
    def _decode(s):
        if not s:
            return ""
        parts = decode_header(s)
        out = []
        for text, enc in parts:
            if isinstance(text, bytes):
                out.append(text.decode(enc or "utf-8", errors="ignore"))
            else:
                out.append(text)
        return "".join(out)

    @staticmethod
    def _extract_body(msg) -> str:
        if msg.is_multipart():
            for part in msg.walk():
                ctype = part.get_content_type()
                if ctype == "text/plain":
                    return part.get_payload(decode=True).decode("utf-8", errors="ignore")
        else:
            return msg.get_payload(decode=True).decode("utf-8", errors="ignore")
        return ""

    def mark_seen(self, uid: str):
        self.seen.add(uid)
        self._save_seen()

    # ---------- SMTP 发信 ----------
    def send(self, to: str, subject: str, body: str) -> bool:
        msg = MIMEText(body, "plain", "utf-8")
        msg["From"] = self.account
        msg["To"] = to
        msg["Subject"] = subject
        with smtplib.SMTP_SSL(config.mail_cfg()["smtp_host"], config.mail_cfg()["smtp_port"]) as s:
            s.login(self.account, self.auth_code)
            s.sendmail(self.account, [to], msg.as_string())
        return True
