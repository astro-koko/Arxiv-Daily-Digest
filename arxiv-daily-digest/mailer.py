import smtplib
import os
import mimetypes
from email.message import EmailMessage


def send_mail(smtp_host, smtp_port, user, password, mail_from, mail_to, subject, html, attachments: list[str]):
    msg = EmailMessage()
    msg["From"] = mail_from
    msg["To"] = mail_to
    msg["Subject"] = subject
    msg.set_content("This is an HTML mail. Please use an HTML-capable client.")
    msg.add_alternative(html, subtype="html")

    for path in attachments or []:
        ctype, _ = mimetypes.guess_type(path)
        maintype, subtype = (ctype or "application/octet-stream").split("/", 1)
        with open(path, "rb") as f:
            msg.add_attachment(f.read(), maintype=maintype, subtype=subtype,
                               filename=os.path.basename(path))

    # 根据端口选择连接方式
    if smtp_port == 465:
        # SSL 连接
        with smtplib.SMTP_SSL(smtp_host, smtp_port) as s:
            s.login(user, password)
            s.send_message(msg)
    else:
        # TLS 连接
        with smtplib.SMTP(smtp_host, smtp_port) as s:
            s.starttls()
            s.login(user, password)
            s.send_message(msg) 