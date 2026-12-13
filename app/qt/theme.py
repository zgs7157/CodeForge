"""深色科技风主题：色板与全局样式表，沿用旧网页版配色。"""
from __future__ import annotations

# 色板（沿用旧深色科技风配色）
BG = "#0a0c11"
PANEL = "#11141c"
PANEL2 = "#151926"
PANEL3 = "#1a2030"
LINE = "rgba(255,255,255,.07)"
LINE_SOLID = "#2b3140"
TEXT = "#e8ebf3"
MUTED = "#8b93a7"
DIM = "#5f6779"
ACCENT = "#7c5cff"
ACCENT2 = "#22d3ee"
OK = "#35d07f"
WARN = "#f5a524"
BAD = "#ff5d5d"
MONO = "Consolas, 'Cascadia Code', 'Microsoft YaHei UI', monospace"
SANS = "'Segoe UI', 'Microsoft YaHei UI', system-ui, sans-serif"

QSS = f"""
QWidget {{
    background: {BG};
    color: {TEXT};
    font-family: {SANS};
    font-size: 13px;
}}
QMainWindow, QDialog {{ background: {BG}; }}
#Sidebar {{ background: {PANEL}; border-right: 1px solid {LINE_SOLID}; }}
#TopBar {{ background: {PANEL}; border-bottom: 1px solid {LINE_SOLID}; }}
#Card {{ background: {PANEL2}; border: 1px solid {LINE_SOLID}; border-radius: 12px; }}
QPushButton {{
    background: {PANEL3};
    color: {TEXT};
    border: 1px solid {LINE_SOLID};
    border-radius: 9px;
    padding: 8px 14px;
}}
QPushButton:hover {{ background: #222939; }}
QPushButton:disabled {{ color: {DIM}; }}
QPushButton#Primary {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                stop:0 {ACCENT}, stop:0.55 #5b8cff, stop:1 {ACCENT2});
    border: 0; color: #fff; font-weight: 700;
}}
QPushButton#Primary:hover {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                stop:0 #8f73ff, stop:0.55 #74a0ff, stop:1 #4fe0f5);
}}
QPushButton#Primary:disabled {{ color: rgba(255,255,255,.55); }}
QPushButton#Nav {{
    background: transparent; border: 0; text-align: left;
    padding: 10px 12px; border-radius: 9px; color: {MUTED};
}}
QPushButton#Nav:hover {{ color: {TEXT}; background: rgba(255,255,255,.05); }}
QPushButton#Nav:checked {{ background: rgba(124,92,255,.16); color: {TEXT}; }}
QLineEdit, QPlainTextEdit, QTextEdit, QComboBox, QSpinBox {{
    background: #0d1119; border: 1px solid {LINE_SOLID}; color: {TEXT};
    border-radius: 9px; padding: 8px 10px;
}}
QLineEdit:focus, QPlainTextEdit:focus, QComboBox:focus {{ border-color: {ACCENT}; }}
QComboBox::drop-down {{ border: 0; }}
QListWidget {{ background: {PANEL2}; border: 1px solid {LINE_SOLID}; border-radius: 12px; }}
QListWidget::item {{ padding: 8px 10px; border-radius: 8px; }}
QListWidget::item:selected {{ background: rgba(124,92,255,.18); color: {TEXT}; }}
QLabel#Muted {{ color: {MUTED}; }}
QLabel#Dim {{ color: {DIM}; }}
QPlainTextEdit#Log, QTextEdit#Code {{ font-family: {MONO}; font-size: 12.5px; }}
QProgressBar {{ background: {PANEL3}; border: 0; border-radius: 6px; height: 8px; }}
QProgressBar::chunk {{ background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                      stop:0 {ACCENT}, stop:1 {ACCENT2}); border-radius: 6px; }}

/* ---- 标签页：修掉默认白边框与被压扁的标题 ---- */
QTabWidget::pane {{ border: 1px solid {LINE_SOLID}; border-radius: 10px;
                    background: {PANEL}; top: -1px; }}
QTabBar {{ qproperty-drawBase: 0; }}
QTabBar::tab {{ background: transparent; color: {MUTED}; padding: 7px 16px;
                border: 0; border-bottom: 2px solid transparent; min-height: 18px; }}
QTabBar::tab:hover {{ color: {TEXT}; }}
QTabBar::tab:selected {{ color: {TEXT}; border-bottom: 2px solid {ACCENT}; }}
QToolTip {{ background: {PANEL3}; color: {TEXT}; border: 1px solid {LINE_SOLID}; }}
QScrollBar:vertical {{ background: transparent; width: 10px; }}
QScrollBar::handle:vertical {{ background: #252a38; border-radius: 8px; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; }}
QScrollBar::handle:horizontal {{ background: #252a38; border-radius: 8px; }}

/* ---- 对齐旧网页版部件 ---- */
#TopBar {{ background: rgba(12,14,20,.72); border-bottom: 1px solid {LINE_SOLID}; }}
#LogoMark {{ background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
             stop:0 {ACCENT}, stop:1 {ACCENT2}); border: 0;
             border-radius: 8px; color: #fff; font-weight: 700; font-size: 15px; }}
#LogoTitle {{ font-size: 15px; font-weight: 700; letter-spacing: .4px; }}
#LogoSub {{ color: {DIM}; font-size: 12px; }}
#Pill {{ background: {PANEL}; border: 1px solid {LINE_SOLID}; border-radius: 999px;
         color: {MUTED}; font-size: 12px; padding: 6px 12px; }}
#SideNew {{ background: {PANEL2}; border: 1px solid {LINE_SOLID}; border-radius: 11px;
            text-align: left; padding: 10px 12px; font-size: 13px; }}
#SideNew:hover {{ border-color: rgba(124,92,255,.5); background: rgba(124,92,255,.1); }}
#SideSec {{ color: {DIM}; font-size: 11px; padding: 12px 8px 4px; }}
#UserRow {{ border-top: 1px solid {LINE_SOLID}; border-radius: 9px; }}
#Avatar {{ background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
           stop:0 {ACCENT}, stop:1 {ACCENT2}); border: 0;
           border-radius: 50%; color: #fff; font-size: 13px; }}
#ModeCard, #LvCard {{ background: {PANEL2}; border: 1px solid {LINE_SOLID}; border-radius: 11px; }}
#ModeCard:checked, #LvCard:checked {{ border-color: rgba(124,92,255,.85);
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                stop:0 rgba(124,92,255,.2), stop:1 rgba(34,211,238,.05)); }}
#Chip {{ background: {PANEL2}; border: 1px solid {LINE_SOLID}; border-radius: 999px;
         color: {MUTED}; font-size: 11.5px; padding: 4px 10px; }}
#Chip:hover {{ color: {TEXT}; border-color: rgba(124,92,255,.45); }}
#SetNav {{ background: transparent; border: 0; text-align: left; padding: 9px 11px;
           border-radius: 9px; color: {MUTED}; font-size: 13px; }}
#SetNav:hover {{ color: {TEXT}; background: rgba(255,255,255,.04); }}
#SetNav:checked {{ background: rgba(124,92,255,.16); color: {TEXT}; }}
#Delivery {{ background: {PANEL}; border-top: 1px solid {LINE_SOLID}; }}
#Approval {{ border: 1px solid rgba(245,165,36,.5); background: rgba(245,165,36,.08);
             border-radius: 12px; }}
#Hud {{ background: {PANEL}; border: 1px solid {LINE_SOLID}; border-radius: 14px; }}
#Hud QPushButton {{ background: transparent; border: 0; color: {MUTED}; padding: 0; }}
#Hud QPushButton:hover {{ color: {BAD}; background: transparent; }}
"""
