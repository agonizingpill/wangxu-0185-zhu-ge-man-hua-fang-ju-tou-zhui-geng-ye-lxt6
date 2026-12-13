"""逐格 · 漫画防剧透追更页。按命令和资源名称注册业务入口。"""
from domain import subscribe_handler
from domain import release_handler
from domain import finish_handler
from domain import refresh_handler
from domain import resume_handler

ACTIONS = {
    'subscribe': subscribe_handler,
    'release': release_handler,
    'finish': finish_handler,
    'refresh': refresh_handler,
    'resume': resume_handler,
}
TABLES = {module.TABLE: module.Model for module in ACTIONS.values()}
NAME = '逐格 · 漫画防剧透追更页'
