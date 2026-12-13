"""账号中心面板：登录 / 注册 / 找回 / 改密 / 绑邮箱 / 登出。"""
from __future__ import annotations

import json
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (QFileDialog, QFormLayout, QHBoxLayout, QLabel, QLineEdit,
                               QPushButton, QVBoxLayout, QWidget, QStackedWidget)

from app import prefs
from app.qt import theme
from app.qt.bridge import Bridge


class AccountPanel(QWidget):
    def __init__(self, bridge: Bridge) -> None:
        super().__init__()
        self.bridge = bridge
        self._code_left = 0
        self._email_ok = True   # 后端是否已配置邮件服务；False 时改走密码二次确认
        self._checked = False   # 本次打开是否已后台校验过登录态
        self._timer = QTimer(self)
        self._timer.setInterval(1000)
        self._timer.timeout.connect(self._tick_code)
        self._build()
        self.refresh()

    # ------------------------------------------------------------ 构建
    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(4, 4, 4, 4)
        root.setSpacing(12)

        title = QLabel("账号与档案")
        title.setStyleSheet(f"font-size:16px;font-weight:700;")
        root.addWidget(title)

        self.stack = QStackedWidget()
        root.addWidget(self.stack)
        self.stack.addWidget(self._build_login())
        self.stack.addWidget(self._build_logged())

        self.hint = QLabel("")
        self.hint.setObjectName("Muted")
        self.hint.setWordWrap(True)
        root.addWidget(self.hint)
        root.addStretch(1)

    def _build_login(self) -> QWidget:
        w = QWidget()
        f = QFormLayout(w)
        f.setSpacing(10)
        self.le_name = QLineEdit()
        self.le_name.setPlaceholderText("用户名（2–20 位）")
        self.le_pass = QLineEdit()
        self.le_pass.setPlaceholderText("密码（至少 6 位）")
        self.le_pass.setEchoMode(QLineEdit.Password)
        f.addRow("用户名", self.le_name)
        f.addRow("密码", self.le_pass)

        row = QHBoxLayout()
        self.btn_login = QPushButton("登录")
        self.btn_login.setObjectName("Primary")
        self.btn_register = QPushButton("注册")
        row.addWidget(self.btn_login)
        row.addWidget(self.btn_register)
        f.addRow(row)

        self.btn_recover_toggle = QPushButton("忘记用户名或密码？")
        f.addRow(self.btn_recover_toggle)

        self.recover_box = QWidget()
        rv = QVBoxLayout(self.recover_box)
        rv.setContentsMargins(0, 0, 0, 0)
        self.recover_hint = QLabel(
            "自助找回暂未开放：云端验证码校验有问题，邮箱找回这条路走不通。\n"
            "需要重置密码或改用户名，请联系管理员：chenzeyu30@outlook.com\n"
            "（管理员不一定 24 小时在线，发邮件说清用户名和情况即可，看到会处理。）")
        self.recover_hint.setObjectName("Muted")
        self.recover_hint.setWordWrap(True)
        # 邮箱要能选中复制，别让用户手敲
        self.recover_hint.setTextInteractionFlags(Qt.TextSelectableByMouse)
        rv.addWidget(self.recover_hint)
        self.recover_box.setVisible(False)
        f.addRow(self.recover_box)

        note = QLabel("账号在云端服务器校验；项目与偏好仍保存在本机。")
        note.setObjectName("Dim")
        note.setWordWrap(True)
        f.addRow(note)

        self.btn_login.clicked.connect(lambda: self._auth("login"))
        self.btn_register.clicked.connect(lambda: self._auth("register"))
        self.btn_recover_toggle.clicked.connect(
            lambda: self.recover_box.setVisible(not self.recover_box.isVisible()))
        # 记住上次登录的用户名，省得连账号也忘
        last = str(prefs.load().get("lastUser") or "")
        if last:
            self.le_name.setText(last)
            self.le_pass.setFocus()
        return w

    def _build_logged(self) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)
        v.setSpacing(12)

        self.lbl_who = QLabel("")
        self.lbl_who.setStyleSheet("font-size:15px;font-weight:700;")
        v.addWidget(self.lbl_who)
        self.lbl_contact = QLabel("")
        self.lbl_contact.setObjectName("Muted")
        v.addWidget(self.lbl_contact)

        # 修改密码
        sec1 = QWidget()
        sec1.setObjectName("Card")
        s1 = QVBoxLayout(sec1)
        s1.addWidget(_section_title("修改密码"))
        self.le_old = QLineEdit(); self.le_old.setEchoMode(QLineEdit.Password)
        self.le_old.setPlaceholderText("当前密码")
        self.le_new = QLineEdit(); self.le_new.setEchoMode(QLineEdit.Password)
        self.le_new.setPlaceholderText("新密码（至少 6 位）")
        self.le_new2 = QLineEdit(); self.le_new2.setEchoMode(QLineEdit.Password)
        self.le_new2.setPlaceholderText("确认新密码")
        s1.addWidget(self.le_old); s1.addWidget(self.le_new); s1.addWidget(self.le_new2)
        self.btn_chg = QPushButton("保存新密码")
        self.btn_chg.setObjectName("Primary")
        s1.addWidget(self.btn_chg)
        v.addWidget(sec1)

        # 绑定邮箱
        sec2 = QWidget()
        sec2.setObjectName("Card")
        s2 = QVBoxLayout(sec2)
        s2.addWidget(_section_title("绑定邮箱"))
        self.le_bind_email = QLineEdit()
        self.le_bind_email.setPlaceholderText("邮箱")
        code_row = QHBoxLayout()
        self.le_bind_code = QLineEdit()
        self.le_bind_code.setPlaceholderText("6 位验证码")
        self.btn_send_code = QPushButton("发送验证码")
        code_row.addWidget(self.le_bind_code)
        code_row.addWidget(self.btn_send_code)
        self.le_bind_pass = QLineEdit(); self.le_bind_pass.setEchoMode(QLineEdit.Password)
        self.le_bind_pass.setPlaceholderText("当前密码（确认本人操作）")
        s2.addWidget(self.le_bind_email)
        s2.addLayout(code_row)
        s2.addWidget(self.le_bind_pass)
        self.btn_bind = QPushButton("绑定 / 换绑邮箱")
        self.btn_bind.setObjectName("Primary")
        s2.addWidget(self.btn_bind)
        v.addWidget(sec2)

        row_out = QHBoxLayout()
        self.btn_export = QPushButton("导出档案包")
        self.btn_import = QPushButton("导入档案包")
        self.btn_logout = QPushButton("退出登录")
        row_out.addWidget(self.btn_export)
        row_out.addWidget(self.btn_import)
        row_out.addWidget(self.btn_logout)
        v.addLayout(row_out)

        keep = QLabel(
            "登录状态存在本机 .session.json，相当于一把钥匙：别删、别外发。"
            "删掉它或重装系统后需要重新登录；真忘了密码只能请管理员重置"
            "（chenzeyu30@outlook.com）。")
        keep.setObjectName("Dim")
        keep.setWordWrap(True)
        v.addWidget(keep)
        v.addStretch(1)

        self.btn_chg.clicked.connect(self._change_password)
        self.btn_send_code.clicked.connect(self._send_code)
        self.btn_bind.clicked.connect(self._bind_email)
        self.btn_logout.clicked.connect(self._logout)
        self.btn_export.clicked.connect(self._export_profile)
        self.btn_import.clicked.connect(self._import_profile)
        return w

    # ------------------------------------------------------------ 状态
    def refresh(self) -> None:
        svc = self.bridge.svc
        if svc.is_logged_in():
            self.stack.setCurrentIndex(1)
            self._fill_user()
            if not self._checked:
                # 恢复的登录态先用一次 me() 验活，令牌过期就退回登录页
                self._checked = True
                self.bridge.run(svc.refresh_me, on_ok=self._on_me_ok)
        else:
            self.stack.setCurrentIndex(0)

    def _on_me_ok(self, user) -> None:
        if user:
            self._fill_user()
            return
        self.bridge.user_changed.emit()
        self.refresh()

    def _fill_user(self) -> None:
        svc = self.bridge.svc
        if not svc.session:
            return
        user = svc.current_user or {}
        name = svc.session.get("name", "")
        admin = " · 管理员" if user.get("isAdmin") else ""
        self.lbl_who.setText(f"已登录：{name}{admin}")
        email = user.get("email") or ""
        phone = user.get("phone") or ""
        self.lbl_contact.setText(
            f"邮箱：{email or '未绑定'}　手机：{phone or '未绑定'}")
        self.le_bind_email.setText(email)

    def _set_hint(self, text: str, bad: bool = False) -> None:
        self.hint.setText(text)
        self.hint.setStyleSheet(f"color:{theme.BAD if bad else theme.MUTED};")

    # ------------------------------------------------------------ 动作
    def _auth(self, kind: str) -> None:
        name = self.le_name.text().strip()
        password = self.le_pass.text()
        if not name or not password:
            self._set_hint("请填写用户名和密码", True)
            return
        self._set_hint("正在校验…")
        self.bridge.run(
            self.bridge.svc.login if kind == "login" else self.bridge.svc.register,
            name, password,
            on_ok=self._on_auth_ok, on_fail=self._on_fail)

    def _on_auth_ok(self, _res: dict) -> None:
        name = self.le_name.text().strip()
        if name:
            p = prefs.load()
            p["lastUser"] = name
            prefs.save(p)
        self.bridge.svc.refresh_me()
        self.bridge.user_changed.emit()
        self.refresh()
        self._set_hint("")
        self.bridge.toast.emit("登录成功")

    def _logout(self) -> None:
        self.bridge.svc.logout()
        self.bridge.user_changed.emit()
        self.refresh()
        self.bridge.toast.emit("已退出")

    def _export_profile(self) -> None:
        self.bridge.run(self.bridge.svc.export_profile,
                        on_ok=self._on_export, on_fail=self._on_fail)

    def _on_export(self, res: dict) -> None:
        bundle = res.get("bundle") or {}
        name = self.bridge.svc.session.get("name", "profile")
        path, _ = QFileDialog.getSaveFileName(self, "导出档案", f"codeforge-profile-{name}.json",
                                              "JSON (*.json)")
        if not path:
            return
        Path(path).write_text(json.dumps(bundle, ensure_ascii=False, indent=2), encoding="utf-8")
        self.bridge.toast.emit("档案已导出；包含凭据，请勿公开分享")

    def _import_profile(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "导入档案", "", "JSON (*.json)")
        if not path:
            return
        try:
            bundle = json.loads(Path(path).read_text(encoding="utf-8"))
        except Exception as e:
            self._set_hint(f"档案文件无法读取：{e}", True)
            return
        self.bridge.run(self.bridge.svc.import_profile, bundle,
                        on_ok=self._on_import, on_fail=self._on_fail)

    def _on_import(self, res: dict) -> None:
        self.bridge.user_changed.emit()
        self.refresh()
        self.bridge.toast.emit("档案已导入：" + res.get("name", ""))

    def _change_password(self) -> None:
        old, new, new2 = self.le_old.text(), self.le_new.text(), self.le_new2.text()
        if len(new) < 6:
            self._set_hint("新密码至少 6 位", True)
            return
        if new != new2:
            self._set_hint("两次输入的新密码不一致", True)
            return
        self._set_hint("正在修改…")
        self.bridge.run(self.bridge.svc.change_password, old, new,
                         on_ok=self._on_pwd_ok, on_fail=self._on_fail)

    def _on_pwd_ok(self, _r: dict) -> None:
        self._set_hint("")
        self.le_old.clear(); self.le_new.clear(); self.le_new2.clear()
        self.bridge.toast.emit("密码已更新")

    def _send_code(self) -> None:
        email = self.le_bind_email.text().strip()
        if not email:
            self._set_hint("先填邮箱", True)
            return
        self._set_hint("正在发送验证码…")
        self.bridge.run(self.bridge.svc.send_email_code, email,
                        on_ok=self._on_code_ok, on_fail=self._on_fail)

    def _on_code_ok(self, res: dict) -> None:
        self._email_ok = bool(res.get("sent", True)) if isinstance(res, dict) else True
        if not self._email_ok:
            self._set_hint("服务器未开启邮件发送，直接填当前密码即可绑定")
            return
        self._set_hint("")
        self._code_left = 60
        self.btn_send_code.setEnabled(False)
        self._timer.start()

    def _tick_code(self) -> None:
        self._code_left -= 1
        if self._code_left <= 0:
            self._timer.stop()
            self.btn_send_code.setEnabled(True)
            self.btn_send_code.setText("发送验证码")
        else:
            self.btn_send_code.setText(f"重新发送（{self._code_left}）")

    def _bind_email(self) -> None:
        email = self.le_bind_email.text().strip()
        code = self.le_bind_code.text().strip()
        passwd = self.le_bind_pass.text()
        if not email or not passwd:
            self._set_hint("填邮箱和当前密码", True)
            return
        if self._email_ok and not code:
            self._set_hint("填邮箱收到的 6 位验证码", True)
            return
        self._set_hint("正在绑定…")
        self.bridge.run(self.bridge.svc.bind_email, email, code, passwd,
                         on_ok=self._on_bind_ok, on_fail=self._on_fail)

    def _on_bind_ok(self, res: dict) -> None:
        self._set_hint("")
        self._fill_user()
        self.bridge.toast.emit("邮箱已绑定")

    def _on_fail(self, err: str) -> None:
        self._set_hint(err.split("\n")[0], True)


def _section_title(text: str) -> QLabel:
    lb = QLabel(text)
    lb.setStyleSheet(f"font-weight:700;color:{theme.TEXT};")
    return lb
