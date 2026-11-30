from aiogram import Router

from . import admin, create, fallback, game, groups, join, menu


def build_router() -> Router:
    root = Router(name="root")
    # Order matters: groups first (leave non-private chats), then commands (work from
    # any state), then feature routers, and the catch-all fallback last.
    root.include_routers(
        groups.router,
        menu.router,
        create.router,
        admin.router,
        join.router,
        game.router,
        fallback.router,
    )
    return root
