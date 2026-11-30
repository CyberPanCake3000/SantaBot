"""All user-facing texts in Russian and English (HTML parse mode).

Values passed into placeholders must already be HTML-escaped by the caller.
"""
from __future__ import annotations

import logging

log = logging.getLogger(__name__)

RU: dict[str, str] = {
    # ---------------------------------------------------------------- general
    "btn_back": "⬅️ Назад",
    "btn_menu": "🏠 Меню",
    "btn_cancel": "✖️ Отмена",
    "btn_skip": "➡️ Пропустить",
    "cancelled": "Действие отменено.",
    "unknown_input": "Не понял 🤔 Воспользуйтесь меню ниже.",
    "outdated_button": "Эта кнопка устарела.",
    "only_text": "Пожалуйста, отправьте ответ текстом.",
    "use_buttons": "Пожалуйста, выберите вариант кнопкой выше или отправьте /cancel.",
    "not_owner": "Это может делать только организатор игры.",
    "game_not_found": "Игра не найдена — возможно, её удалили.",
    "not_member": "Вы не участвуете в этой игре.",
    "saved": "✅ Сохранено.",
    "not_set": "не задано",
    "not_filled": "<i>не заполнено</i>",
    "dash": "—",
    "err_too_long": "Слишком длинно — максимум {max} символов.",
    # ------------------------------------------------------------------- menu
    "menu_title": "🎅 <b>Тайный Санта</b>",
    "menu_games": "Ваши игры:",
    "menu_no_games": (
        "Я помогу провести Тайного Санту с друзьями, семьёй или коллегами: соберу участников, "
        "проведу жеребьёвку и напомню о важных датах.\n\n"
        "У вас пока нет игр. Создайте свою или присоединитесь по коду приглашения."
    ),
    "btn_new_game": "➕ Создать игру",
    "btn_join": "🔑 Присоединиться по коду",
    "btn_language": "🌐 Язык / Language",
    "btn_help": "❓ Как это работает",
    "choose_language": "Выберите язык / Choose your language:",
    "language_set": "Готово! Теперь выбран русский в качестве дефолтного языка 🇷🇺",
    "help": (
        "🎅 <b>Как работает Тайный Санта</b>\n\n"
        "1. Организатор создаёт игру: название, бюджет подарка, часовой пояс, дату жеребьёвки "
        "и (по желанию) дату обмена подарками.\n"
        "2. Бот выдаёт ссылку и код приглашения — их нужно отправить друзьям.\n"
        "3. Участники присоединяются и заполняют анкету: имя, что хотят получить и чего точно не хотят. "
        "Тем, кто не заполнил анкету, бот каждый день напоминает об этом.\n"
        "4. В момент жеребьёвки бот случайно распределяет, кто кому дарит подарок, и присылает каждому "
        "имя и анкету его получателя. После жеребьёвки присоединиться уже нельзя.\n"
        "5. Через бота можно анонимно написать своему получателю или своему Санте "
        "(если организатор не отключил эту функцию).\n"
        "6. Бот напоминает о жеребьёвке, присылает уведомления за неделю, накануне и в день обмена подарками.\n\n"
        "Санта работает только в личных сообщениях.\n\n"
        "<b>Команды</b>\n"
        "/start — главное меню\n"
        "/new — создать игру\n"
        "/join — присоединиться по коду\n"
        "/language — сменить язык\n"
        "/cancel — отменить текущее действие"
    ),
    "cmd_start": "Главное меню",
    "cmd_new": "Создать игру",
    "cmd_join": "Присоединиться по коду",
    "cmd_language": "Сменить язык",
    "cmd_help": "Как это работает",
    "cmd_cancel": "Отменить действие",
    # ----------------------------------------------------------------- status
    "status_registration": "идёт набор участников",
    "status_drawing": "идёт жеребьёвка",
    "status_drawn": "жеребьёвка проведена",
    "status_finished": "игра завершена",
    # ---------------------------------------------------------------- create
    "create_limit": (
        "У вас уже {count} незавершённых игр — это максимум. "
        "Дождитесь окончания одной из них или удалите её."
    ),
    "create_name": (
        "🎄 <b>Создаём новую игру!</b>\n\n"
        "<b>Шаг 1/5.</b> Как назовём игру? Например: «Офис 2026» или «Семья»."
    ),
    "err_game_name": "Название должно быть от 1 до 64 символов.",
    "create_budget": (
        "<b>Шаг 2/5.</b> Сколько тратим на подарок? Напишите среднюю сумму или диапазон "
        "и валюту, например: <code>3000 ₽</code> или <code>50-100 €</code>."
    ),
    "err_budget": (
        "Не получилось распознать сумму. Примеры: <code>3000 ₽</code>, <code>50-100 €</code>, "
        "<code>от 2000 до 3000 руб</code>"
    ),
    "create_currency": "В какой валюте сумма {amount}?",
    "btn_currency_other": "Другая",
    "create_currency_custom": "Напишите валюту (до 10 символов), например: <code>BYN</code>",
    "err_currency": "Валюта должна быть от 1 до 10 символов и без цифр.",
    "create_timezone": (
        "<b>Шаг 3/5.</b> Выберите часовой пояс игры — по нему я проведу жеребьёвку "
        "и буду присылать уведомления."
    ),
    "btn_tz_other": "✍️ Другой",
    "tz_custom_prompt": (
        "Напишите часовой пояс в формате IANA (например, <code>Europe/Paris</code>) "
        "или смещение от UTC (например, <code>UTC+3</code>)."
    ),
    "err_timezone": (
        "Не знаю такого часового пояса. Примеры: <code>Europe/Moscow</code>, "
        "<code>Asia/Tbilisi</code>, <code>UTC+4</code>."
    ),
    "create_draw": (
        "<b>Шаг 4/5.</b> Когда провести жеребьёвку? После неё присоединиться к игре будет нельзя.\n\n"
        "Формат: <code>ДД.ММ.ГГГГ ЧЧ:ММ</code> — время можно не указывать, тогда будет {default_time}.\n"
        "Сейчас в часовом поясе игры: {now}"
    ),
    "err_date_format": "Не понял дату. Пример: <code>{example}</code>",
    "err_draw_past": "Дата жеребьёвки должна быть в будущем.",
    "create_exchange": (
        "<b>Шаг 5/5.</b> Когда обмен подарками? Это необязательно, но с датой я пришлю всем "
        "напоминания за неделю, накануне и в сам день.\n\n"
        "Формат: <code>ДД.ММ.ГГГГ</code>"
    ),
    "err_exchange_before_draw": "Обмен подарками не может быть раньше жеребьёвки ({draw}).",
    "err_exchange_past": "Дата обмена не может быть в прошлом.",
    "create_participate": "Вы тоже участвуете в обмене подарками или только организуете игру?",
    "btn_participate_yes": "🎁 Участвую",
    "btn_participate_no": "📋 Только организую",
    "create_confirm": "<b>Проверьте настройки:</b>\n\n{summary}\n\n{role}\n\nВсё верно?",
    "role_participant": "🎁 Вы участвуете в обмене.",
    "role_organizer": "📋 Вы только организуете игру.",
    "btn_create": "✅ Создать игру",
    "game_created": (
        "🎉 Игра <b>{name}</b> создана!\n\n"
        "Ниже — приглашение: перешлите его в общий чат или отправьте друзьям. "
        "Присоединиться можно по ссылке или по коду <code>{code}</code>.\n\n"
        "Дополнительные настройки — лимит участников, правила, анонимный чат и исключения пар — "
        "в разделе «⚙️ Управление»."
    ),
    "invite_text": (
        "🎅 Приглашаю в <b>Тайного Санту</b> «{name}»!\n\n"
        "{info}\n\n"
        "Чтобы участвовать, нажмите кнопку ниже или отправьте боту @{bot} код <code>{code}</code>."
    ),
    "btn_join_game": "🎁 Участвовать",
    "btn_share": "📤 Поделиться",
    "share_text": "Присоединяйся к Тайному Санте «{name}»! 🎅",
    # ------------------------------------------------------------- game info
    "info_owner": "👑 Организатор: {name}",
    "info_budget": "💰 Бюджет подарка: {budget}",
    "info_draw": "🎲 Жеребьёвка: {date}",
    "info_exchange": "🎁 Обмен подарками: {date}",
    "info_exchange_none": "🎁 Обмен подарками: дата не назначена",
    "info_timezone": "🌍 Часовой пояс: {tz}",
    "info_participants": "👥 Участников: {count}",
    "info_participants_max": "👥 Участников: {count} из {max}",
    "info_anon_on": "💬 Анонимный чат: включён",
    "info_anon_off": "💬 Анонимный чат: выключен",
    "info_code": "🔑 Код приглашения: <code>{code}</code>",
    "info_rules": "📜 Правила: {rules}",
    "info_status": "📌 Статус: {status}",
    # ------------------------------------------------------------- game card
    "game_title": "🎄 <b>{name}</b>",
    "card_profile_ok": "✅ Ваша анкета заполнена.",
    "card_profile_missing": "⚠️ Ваша анкета не заполнена — Санте будет сложно выбрать подарок!",
    "card_organizer_only": "📋 Вы организатор и не участвуете в обмене.",
    "card_recipient": "🎁 Вы — Тайный Санта для: <b>{name}</b>",
    "card_no_recipient": "🎁 Получатель пока не назначен.",
    "btn_profile": "📝 Моя анкета",
    "btn_leave": "🚪 Выйти из игры",
    "btn_participate": "🙋 Участвовать самому",
    "btn_my_recipient": "🎁 Мой получатель",
    "btn_write_recipient": "✉️ Написать получателю",
    "btn_write_santa": "✉️ Написать Санте",
    "btn_manage": "⚙️ Управление",
    "btn_invite": "🔗 Приглашение",
    "btn_open_game": "🎄 Открыть игру",
    # ------------------------------------------------------------------ leave
    "leave_confirm": "Точно выйти из игры «{name}»? Ваша анкета будет удалена.",
    "btn_leave_confirm": "🚪 Да, выйти",
    "left_game": "Вы вышли из игры «{name}».",
    "leave_after_draw": (
        "Жеребьёвка уже прошла — выйти самостоятельно нельзя. "
        "Если очень нужно, попросите организатора исключить вас."
    ),
    # ------------------------------------------------------------------- join
    "join_prompt": "Отправьте код приглашения (8 символов) или ссылку на игру.",
    "err_code": "Игра с таким кодом не найдена. Проверьте код и попробуйте ещё раз.",
    "invitation": "🎅 Вас приглашают в <b>Тайного Санту</b> «{name}»!\n\n{info}\n\nУчаствуете?",
    "btn_join_confirm": "✅ Участвую!",
    "btn_decline": "Не сейчас",
    "join_closed": "Жеребьёвка в игре «{name}» уже прошла — присоединиться нельзя 😔",
    "join_full": "В игре «{name}» уже максимальное число участников ({max}).",
    "already_member": "Вы уже участвуете в этой игре!",
    "joined": (
        "🎉 Вы в игре «{name}»! Заполните короткую анкету — она поможет вашему Санте с выбором подарка."
    ),
    "owner_new_participant": "👋 {name} присоединяется к игре «{game}». Участников: {count}.",
    # ---------------------------------------------------------------- profile
    "profile_ask_name": "👤 Как представить вас вашему Санте? Напишите имя (до 64 символов).",
    "btn_use_tg_name": "Использовать «{name}»",
    "profile_ask_wishes": (
        "💝 Что бы вы хотели получить в подарок? Можно несколько вариантов, ссылки, размеры — "
        "всё, что поможет Санте."
    ),
    "profile_ask_dislikes": (
        "🙅 Что вам точно <b>не</b> стоит дарить? Аллергии, «только не носки» и т.п. Можно пропустить."
    ),
    "profile_current": "\n\nСейчас: {value}",
    "err_profile_name": "Имя должно быть от 1 до 64 символов.",
    "profile_done": "✅ Анкета сохранена! Я напишу, когда пройдёт жеребьёвка.",
    "profile_done_drawn": "✅ Анкета сохранена! Ваш Санта увидит обновления.",
    "profile_view": (
        "<b>Ваша анкета в игре «{game}»</b>\n\n"
        "👤 Имя: {name}\n"
        "💝 Хочу: {wishes}\n"
        "🙅 Не хочу: {dislikes}"
    ),
    "btn_edit_name": "✏️ Имя",
    "btn_edit_wishes": "✏️ Хочу",
    "btn_edit_dislikes": "✏️ Не хочу",
    # -------------------------------------------------------------- recipient
    "recipient_card": (
        "Ваш получатель: <b>{name}</b>\n\n"
        "💝 Хочет: {wishes}\n"
        "🙅 Не хочет: {dislikes}\n\n"
        "💰 Бюджет: {budget}"
    ),
    "recipient_card_exchange": "\n📅 Обмен подарками: {date}",
    "draw_done": (
        "🎲 <b>Жеребьёвка в игре «{game}» состоялась!</b>\n\n"
        "Теперь вы — Тайный Санта 🎅 Никому не рассказывайте, кому дарите подарок!\n\n"
    ),
    "owner_draw_done": "🎲 Жеребьёвка в игре «{game}» проведена! Участников: {count}. Все узнали, кому дарят подарок.",
    "recipient_changed": "🔄 Ваш получатель в игре «{game}» выбыл. Вам назначен новый получатель:\n\n",
    "recipient_reassigned": "🔄 В игре «{game}» поменялся состав, и у вас новый получатель:\n\n",
    "recipient_gone": (
        "😔 Ваш получатель в игре «{game}» выбыл, а заменить его некем — в игре слишком мало участников."
    ),
    "recipient_updated": "✏️ Ваш получатель в игре «{game}» обновил анкету:\n\n",
    "no_recipient": "Получатель пока не назначен.",
    # ------------------------------------------------------------- anon chat
    "anon_prompt_recipient": (
        "✉️ Напишите сообщение получателю — он не узнает, что это вы. "
        "Можно отправить текст, фото, стикер или голосовое."
    ),
    "anon_prompt_santa": (
        "✉️ Напишите сообщение своему Санте — например, уточните размер или пожелания. "
        "Можно отправить текст, фото, стикер или голосовое."
    ),
    "anon_from_santa": "📨 Сообщение от вашего Тайного Санты (игра «{game}»):",
    "anon_from_recipient": "📨 Сообщение от вашего получателя {name} (игра «{game}»):",
    "btn_reply": "↩️ Ответить",
    "anon_sent": "✅ Сообщение доставлено!",
    "anon_failed": "😔 Не удалось доставить сообщение.",
    "anon_unavailable": "Сейчас написать некому.",
    "anon_disabled": "Организатор отключил анонимный чат в этой игре.",
    # ------------------------------------------------------------------ admin
    "admin_title": "⚙️ <b>Управление игрой «{name}»</b>\n\n{info}",
    "admin_draw_error_not_enough": "⚠️ Жеребьёвка не состоялась: нужно минимум {min} участника.",
    "admin_draw_error_impossible": (
        "⚠️ Жеребьёвка не состоялась: с текущими исключениями невозможно распределить пары."
    ),
    "admin_draw_error_error": "⚠️ Жеребьёвка не состоялась из-за внутренней ошибки. Попробуйте ещё раз.",
    "btn_edit_game_name": "✏️ Название",
    "btn_edit_budget": "💰 Бюджет",
    "btn_edit_tz": "🌍 Часовой пояс",
    "btn_edit_draw": "🎲 Дата жеребьёвки",
    "btn_edit_exchange": "🎁 Дата обмена",
    "btn_edit_max": "👥 Лимит участников",
    "btn_edit_rules": "📜 Правила",
    "btn_anon_on": "💬 Анонимный чат: вкл",
    "btn_anon_off": "💬 Анонимный чат: выкл",
    "btn_people": "👥 Участники",
    "btn_exclusions": "🚫 Исключения пар",
    "btn_draw_now": "🎲 Провести жеребьёвку сейчас",
    "btn_delete": "🗑 Удалить игру",
    "current_value": "\n\nСейчас: {value}",
    "edit_name_prompt": "Напишите новое название игры.{current}",
    "edit_budget_prompt": (
        "Напишите новый бюджет — среднюю сумму или диапазон, например <code>3000 ₽</code> "
        "или <code>50-100 €</code>.{current}"
    ),
    "edit_tz_prompt": "Выберите часовой пояс. Время жеребьёвки сохранится по местным часам.{current}",
    "edit_draw_prompt": "Напишите новую дату жеребьёвки: <code>ДД.ММ.ГГГГ ЧЧ:ММ</code>.{current}",
    "edit_exchange_prompt": "Напишите дату обмена подарками: <code>ДД.ММ.ГГГГ</code>.{current}",
    "btn_clear_exchange": "🗑 Убрать дату обмена",
    "edit_max_prompt": (
        "Напишите максимальное число участников (от {min} до {hard}) или 0, чтобы убрать лимит.{current}"
    ),
    "err_max": "Нужно число от {min} до {hard} или 0.",
    "edit_rules_prompt": (
        "Напишите правила или пожелания для участников (до 1000 символов): место встречи, "
        "формат подарков и т.д. Отправьте «-», чтобы очистить.{current}"
    ),
    "btn_clear_rules": "🗑 Очистить правила",
    "no_limit": "без ограничений",
    "edit_locked_after_draw": "Жеребьёвка уже прошла — эту настройку менять нельзя.",
    "err_draw_after_exchange": "Жеребьёвка не может быть позже обмена подарками ({exchange}).",
    "game_changed": "✏️ Организатор изменил настройки игры «{game}»:\n{change}",
    # ----------------------------------------------------------- participants
    "people_title": "👥 <b>Участники игры «{name}»</b> ({count})\n\n{list}",
    "people_legend": "\n\n✅ — анкета заполнена, ⏳ — ещё нет.",
    "people_kick_hint": "\nЧтобы исключить участника, нажмите на кнопку с его именем.",
    "people_empty": "Пока никто не присоединился. Отправьте друзьям приглашение!",
    "kick_confirm": "Исключить участника {name} из игры?",
    "kick_confirm_drawn": "\n\nЖеребьёвка уже прошла: его Санте автоматически назначат нового получателя.",
    "btn_kick_confirm": "Да, исключить",
    "kicked_done": "Участник {name} исключён из игры.",
    "you_were_kicked": "Организатор исключил вас из игры «{game}».",
    "owner_participant_left": "🚪 {name} покидает игру «{game}». Участников: {count}.",
    "owner_participant_blocked": (
        "🚫 {name} заблокировал(а) бота и больше не участвует в игре «{game}». Участников: {count}."
    ),
    # ------------------------------------------------------------- exclusions
    "excl_title": (
        "🚫 <b>Исключения пар</b>\n\n"
        "Люди из одной пары не будут дарить подарки друг другу — например, супруги "
        "или те, кто и так обменивается подарками.\n\n{list}"
    ),
    "excl_empty": "Исключений пока нет.",
    "btn_excl_add": "➕ Добавить пару",
    "excl_pick_first": "Выберите первого участника пары:",
    "excl_pick_second": "Кто не должен обмениваться подарками с {name}?",
    "excl_added": "Пара добавлена.",
    "excl_removed": "Пара удалена.",
    "excl_exists": "Такая пара уже есть.",
    "excl_need_people": "Для исключений нужно минимум 2 участника.",
    "excl_locked": "После жеребьёвки исключения менять нельзя.",
    # ------------------------------------------------------------------- draw
    "draw_confirm": (
        "Провести жеребьёвку прямо сейчас? После неё новые участники не смогут присоединиться.\n\n"
        "Участников: {count}."
    ),
    "btn_draw_confirm": "🎲 Да, провести",
    "draw_already": "Жеребьёвка уже проведена.",
    "draw_failed_not_enough": (
        "⚠️ Жеребьёвка в игре «{game}» не состоялась: участников {count}, а нужно минимум {min}. "
        "Пригласите ещё людей, а потом проведите жеребьёвку вручную или перенесите дату."
    ),
    "draw_failed_impossible": (
        "⚠️ Жеребьёвка в игре «{game}» не состоялась: с текущими исключениями невозможно "
        "распределить пары. Уберите часть исключений и запустите жеребьёвку снова."
    ),
    "draw_failed_error": "⚠️ Жеребьёвка в игре «{game}» не состоялась из-за внутренней ошибки. Попробуйте ещё раз.",
    # ----------------------------------------------------------------- delete
    "delete_confirm": (
        "Удалить игру «{name}»? Все участники получат уведомление. Это действие нельзя отменить."
    ),
    "btn_delete_confirm": "🗑 Да, удалить",
    "game_deleted_owner": "Игра «{name}» удалена.",
    "game_deleted_notice": "😔 Организатор отменил игру «{name}».",
    # ---------------------------------------------------------- notifications
    "notify_draw_tomorrow": "⏳ Завтра в {time} — жеребьёвка в игре «{game}»!",
    "notify_draw_tomorrow_profile": "\n\n⚠️ Не забудьте заполнить анкету, чтобы Санта знал, что вам подарить.",
    "notify_draw_tomorrow_owner": "⏳ Завтра в {time} — жеребьёвка в игре «{game}». Участников: {count}.",
    "notify_draw_tomorrow_owner_low": "\n\n⚠️ Для жеребьёвки нужно минимум {min} участника — пригласите ещё людей!",
    "notify_exchange_week": (
        "🎄 До обмена подарками в игре «{game}» осталась неделя ({date})! "
        "Самое время найти подарок для {recipient} 🎁"
    ),
    "notify_exchange_tomorrow": "🎁 Завтра обмен подарками в игре «{game}»! Не забудьте подарок для {recipient}.",
    "notify_exchange_today": "🎉 Сегодня обмен подарками в игре «{game}»! С наступающим! 🎅",
    "notify_exchange_week_plain": "🎄 До обмена подарками в игре «{game}» осталась неделя ({date})!",
    "notify_exchange_tomorrow_plain": "🎁 Завтра обмен подарками в игре «{game}»!",
    "notify_exchange_today_plain": "🎉 Сегодня обмен подарками в игре «{game}»! С наступающим! 🎅",
    "reminder_profile": (
        "⏰ Вы ещё не заполнили анкету в игре «{game}». Санте нужно знать, что вам подарить!"
    ),
    "btn_fill_profile": "📝 Заполнить анкету",
    # -------------------------------------------------------------- farewell
    "farewell": (
        "🎄✨ <b>Игра «{game}» подошла к концу!</b>\n\n"
        "Спасибо, что были Тайным Сантой! Надеемся, ваш подарок вызвал улыбку, "
        "а полученный — согрел сердце.\n\n"
        "Группа участников распущена. Захотите повторить — просто создайте новую игру. "
        "С праздниками!"
    ),
    "farewell_owner": "\n\n👑 И отдельное спасибо вам за организацию — без вас этого праздника бы не было!",
    "farewell_organizer": (
        "🎄✨ <b>Игра «{game}» подошла к концу!</b>\n\n"
        "Спасибо, что подарили близким этот праздник! Без организатора не было бы "
        "ни жеребьёвки, ни сюрпризов.\n\n"
        "Группа участников распущена. Захотите повторить — просто создайте новую игру. "
        "С праздниками! ❤️"
    ),
}

EN: dict[str, str] = {
    # ---------------------------------------------------------------- general
    "btn_back": "⬅️ Back",
    "btn_menu": "🏠 Menu",
    "btn_cancel": "✖️ Cancel",
    "btn_skip": "⏭ Skip",
    "cancelled": "Cancelled.",
    "unknown_input": "I didn't get that 🤔 Please use the menu below.",
    "outdated_button": "This button is outdated.",
    "only_text": "Please reply with text.",
    "use_buttons": "Please choose an option with the buttons above, or send /cancel.",
    "not_owner": "Only the game organizer can do this.",
    "game_not_found": "Game not found — it may have been deleted.",
    "not_member": "You are not in this game.",
    "saved": "✅ Saved.",
    "not_set": "not set",
    "not_filled": "<i>not filled in</i>",
    "dash": "—",
    "err_too_long": "Too long — {max} characters max.",
    # ------------------------------------------------------------------- menu
    "menu_title": "🎅 <b>Secret Santa</b>",
    "menu_games": "Your games:",
    "menu_no_games": (
        "I'll help you run a Secret Santa with friends, family or colleagues: gather participants, "
        "run the draw and remind everyone about important dates.\n\n"
        "You don't have any games yet. Create one or join with an invite code."
    ),
    "btn_new_game": "➕ Create a game",
    "btn_join": "🔑 Join with a code",
    "btn_language": "🌐 Язык / Language",
    "btn_help": "❓ How it works",
    "choose_language": "Выберите язык / Choose your language:",
    "language_set": "Done! I'll speak English now 🇬🇧",
    "help": (
        "🎅 <b>How Secret Santa works</b>\n\n"
        "1. The organizer creates a game: name, gift budget, timezone, draw date and "
        "(optionally) the gift exchange date.\n"
        "2. The bot gives an invite link and code — send them to your friends.\n"
        "3. Participants join and fill in a profile: name, what they'd like and what they definitely "
        "don't want. Those who haven't filled it in get a daily reminder.\n"
        "4. At the draw time the bot randomly decides who gives a present to whom and sends everyone "
        "the name and profile of their recipient. Nobody can join after the draw.\n"
        "5. You can anonymously message your recipient or your Santa through the bot "
        "(unless the organizer turned it off).\n"
        "6. The bot reminds about the draw and sends notifications a week before, the day before "
        "and on the gift exchange day.\n\n"
        "I only work in private messages.\n\n"
        "<b>Commands</b>\n"
        "/start — main menu\n"
        "/new — create a game\n"
        "/join — join with a code\n"
        "/language — change language\n"
        "/cancel — cancel the current action"
    ),
    "cmd_start": "Main menu",
    "cmd_new": "Create a game",
    "cmd_join": "Join with a code",
    "cmd_language": "Change language",
    "cmd_help": "How it works",
    "cmd_cancel": "Cancel the current action",
    # ----------------------------------------------------------------- status
    "status_registration": "registration is open",
    "status_drawing": "the draw is running",
    "status_drawn": "the draw is done",
    "status_finished": "the game is over",
    # ---------------------------------------------------------------- create
    "create_limit": (
        "You already have {count} unfinished games — that's the maximum. "
        "Wait until one of them ends or delete it."
    ),
    "create_name": (
        "🎄 <b>Let's create a new game!</b>\n\n"
        "<b>Step 1/5.</b> What should we call it? For example: “Office 2026” or “Family”."
    ),
    "err_game_name": "The name must be 1 to 64 characters long.",
    "create_budget": (
        "<b>Step 2/5.</b> How much should a gift cost? Send an average amount or a range "
        "with the currency, for example: <code>50 $</code> or <code>50-100 €</code>."
    ),
    "err_budget": (
        "I couldn't read the amount. Examples: <code>50 $</code>, <code>50-100 €</code>, "
        "<code>from 20 to 30 usd</code>"
    ),
    "create_currency": "Which currency is {amount} in?",
    "btn_currency_other": "Other",
    "create_currency_custom": "Type the currency (up to 10 characters), for example: <code>BYN</code>",
    "err_currency": "The currency must be 1 to 10 characters long with no digits.",
    "create_timezone": (
        "<b>Step 3/5.</b> Choose the game's timezone — I'll use it for the draw and for notifications."
    ),
    "btn_tz_other": "✍️ Other",
    "tz_custom_prompt": (
        "Type the timezone as an IANA name (e.g. <code>Europe/Paris</code>) "
        "or a UTC offset (e.g. <code>UTC+3</code>)."
    ),
    "err_timezone": (
        "I don't know this timezone. Examples: <code>Europe/London</code>, "
        "<code>America/Chicago</code>, <code>UTC-5</code>."
    ),
    "create_draw": (
        "<b>Step 4/5.</b> When should the draw happen? Nobody can join after it.\n\n"
        "Format: <code>DD.MM.YYYY HH:MM</code> — the time is optional, {default_time} by default.\n"
        "Current time in the game's timezone: {now}"
    ),
    "err_date_format": "I couldn't read the date. Example: <code>{example}</code>",
    "err_draw_past": "The draw date must be in the future.",
    "create_exchange": (
        "<b>Step 5/5.</b> When is the gift exchange? It's optional, but with a date I'll remind "
        "everyone a week before, the day before and on the day itself.\n\n"
        "Format: <code>DD.MM.YYYY</code>"
    ),
    "err_exchange_before_draw": "The gift exchange can't be before the draw ({draw}).",
    "err_exchange_past": "The exchange date can't be in the past.",
    "create_participate": "Will you take part in the gift exchange too, or just organize the game?",
    "btn_participate_yes": "🎁 I'm playing",
    "btn_participate_no": "📋 Just organizing",
    "create_confirm": "<b>Check the settings:</b>\n\n{summary}\n\n{role}\n\nAll good?",
    "role_participant": "🎁 You take part in the exchange.",
    "role_organizer": "📋 You only organize the game.",
    "btn_create": "✅ Create the game",
    "game_created": (
        "🎉 The game <b>{name}</b> is created!\n\n"
        "Below is the invitation: forward it to your group chat or send it to friends. "
        "People can join with the link or with the code <code>{code}</code>.\n\n"
        "Extra settings — participant limit, rules, anonymous chat and pair exclusions — "
        "are in “⚙️ Manage”."
    ),
    "invite_text": (
        "🎅 You're invited to <b>Secret Santa</b> “{name}”!\n\n"
        "{info}\n\n"
        "To join, tap the button below or send the code <code>{code}</code> to @{bot}."
    ),
    "btn_join_game": "🎁 Join",
    "btn_share": "📤 Share",
    "share_text": "Join the Secret Santa “{name}”! 🎅",
    # ------------------------------------------------------------- game info
    "info_owner": "👑 Organizer: {name}",
    "info_budget": "💰 Gift budget: {budget}",
    "info_draw": "🎲 Draw: {date}",
    "info_exchange": "🎁 Gift exchange: {date}",
    "info_exchange_none": "🎁 Gift exchange: no date set",
    "info_timezone": "🌍 Timezone: {tz}",
    "info_participants": "👥 Participants: {count}",
    "info_participants_max": "👥 Participants: {count} of {max}",
    "info_anon_on": "💬 Anonymous chat: on",
    "info_anon_off": "💬 Anonymous chat: off",
    "info_code": "🔑 Invite code: <code>{code}</code>",
    "info_rules": "📜 Rules: {rules}",
    "info_status": "📌 Status: {status}",
    # ------------------------------------------------------------- game card
    "game_title": "🎄 <b>{name}</b>",
    "card_profile_ok": "✅ Your profile is filled in.",
    "card_profile_missing": "⚠️ Your profile isn't filled in — your Santa will struggle to pick a gift!",
    "card_organizer_only": "📋 You're the organizer and don't take part in the exchange.",
    "card_recipient": "🎁 You are the Secret Santa for: <b>{name}</b>",
    "card_no_recipient": "🎁 No recipient assigned yet.",
    "btn_profile": "📝 My profile",
    "btn_leave": "🚪 Leave the game",
    "btn_participate": "🙋 Take part myself",
    "btn_my_recipient": "🎁 My recipient",
    "btn_write_recipient": "✉️ Message my recipient",
    "btn_write_santa": "✉️ Message my Santa",
    "btn_manage": "⚙️ Manage",
    "btn_invite": "🔗 Invitation",
    "btn_open_game": "🎄 Open the game",
    # ------------------------------------------------------------------ leave
    "leave_confirm": "Really leave “{name}”? Your profile will be deleted.",
    "btn_leave_confirm": "🚪 Yes, leave",
    "left_game": "You left “{name}”.",
    "leave_after_draw": (
        "The draw has already happened, so you can't leave on your own. "
        "If you really need to, ask the organizer to remove you."
    ),
    # ------------------------------------------------------------------- join
    "join_prompt": "Send the invite code (8 characters) or the game link.",
    "err_code": "No game with this code. Check the code and try again.",
    "invitation": "🎅 You're invited to <b>Secret Santa</b> “{name}”!\n\n{info}\n\nAre you in?",
    "btn_join_confirm": "✅ I'm in!",
    "btn_decline": "Not now",
    "join_closed": "The draw in “{name}” has already happened — joining is closed 😔",
    "join_full": "“{name}” already has the maximum number of participants ({max}).",
    "already_member": "You're already in this game!",
    "joined": "🎉 You're in “{name}”! Fill in a short profile — it will help your Santa choose a gift.",
    "owner_new_participant": "👋 {name} joined “{game}”. Participants: {count}.",
    # ---------------------------------------------------------------- profile
    "profile_ask_name": "👤 How should I introduce you to your Santa? Send your name (up to 64 characters).",
    "btn_use_tg_name": "Use “{name}”",
    "profile_ask_wishes": (
        "💝 What would you like to get? Several ideas, links, sizes — anything that helps your Santa."
    ),
    "profile_ask_dislikes": (
        "🙅 What should you definitely <b>not</b> get? Allergies, “no socks please”, etc. You can skip this."
    ),
    "profile_current": "\n\nCurrently: {value}",
    "err_profile_name": "The name must be 1 to 64 characters long.",
    "profile_done": "✅ Profile saved! I'll message you when the draw happens.",
    "profile_done_drawn": "✅ Profile saved! Your Santa will see the update.",
    "profile_view": (
        "📝 <b>Your profile in “{game}”</b>\n\n"
        "👤 Name: {name}\n"
        "💝 I'd like: {wishes}\n"
        "🙅 I don't want: {dislikes}"
    ),
    "btn_edit_name": "✏️ Name",
    "btn_edit_wishes": "✏️ I'd like",
    "btn_edit_dislikes": "✏️ I don't want",
    # -------------------------------------------------------------- recipient
    "recipient_card": (
        "🎁 Your recipient: <b>{name}</b>\n\n"
        "💝 Would like: {wishes}\n"
        "🙅 Doesn't want: {dislikes}\n\n"
        "💰 Budget: {budget}"
    ),
    "recipient_card_exchange": "\n📅 Gift exchange: {date}",
    "draw_done": (
        "🎲 <b>The draw in “{game}” has happened!</b>\n\n"
        "You are now a Secret Santa 🎅 Don't tell anyone who you're giving a present to!\n\n"
    ),
    "owner_draw_done": "🎲 The draw in “{game}” is done! Participants: {count}. Everyone knows who they're giving a gift to.",
    "recipient_changed": "🔄 Your recipient in “{game}” left the game. Here is your new recipient:\n\n",
    "recipient_reassigned": "🔄 The line-up in “{game}” changed, and you have a new recipient:\n\n",
    "recipient_gone": (
        "😔 Your recipient in “{game}” left the game, and there's nobody to replace them — "
        "too few participants are left."
    ),
    "recipient_updated": "✏️ Your recipient in “{game}” updated their profile:\n\n",
    "no_recipient": "No recipient assigned yet.",
    # ------------------------------------------------------------- anon chat
    "anon_prompt_recipient": (
        "✉️ Write a message to your recipient — they won't know it's you. "
        "Text, photos, stickers and voice messages all work."
    ),
    "anon_prompt_santa": (
        "✉️ Write a message to your Santa — for example, to clarify a size or a wish. "
        "Text, photos, stickers and voice messages all work."
    ),
    "anon_from_santa": "📨 A message from your Secret Santa (game “{game}”):",
    "anon_from_recipient": "📨 A message from your recipient {name} (game “{game}”):",
    "btn_reply": "↩️ Reply",
    "anon_sent": "✅ Message delivered!",
    "anon_failed": "😔 Couldn't deliver the message.",
    "anon_unavailable": "There's nobody to write to right now.",
    "anon_disabled": "The organizer turned off the anonymous chat in this game.",
    # ------------------------------------------------------------------ admin
    "admin_title": "⚙️ <b>Managing “{name}”</b>\n\n{info}",
    "admin_draw_error_not_enough": "⚠️ The draw didn't happen: at least {min} participants are needed.",
    "admin_draw_error_impossible": (
        "⚠️ The draw didn't happen: with the current exclusions it's impossible to make pairs."
    ),
    "admin_draw_error_error": "⚠️ The draw didn't happen because of an internal error. Please try again.",
    "btn_edit_game_name": "✏️ Name",
    "btn_edit_budget": "💰 Budget",
    "btn_edit_tz": "🌍 Timezone",
    "btn_edit_draw": "🎲 Draw date",
    "btn_edit_exchange": "🎁 Exchange date",
    "btn_edit_max": "👥 Participant limit",
    "btn_edit_rules": "📜 Rules",
    "btn_anon_on": "💬 Anonymous chat: on",
    "btn_anon_off": "💬 Anonymous chat: off",
    "btn_people": "👥 Participants",
    "btn_exclusions": "🚫 Pair exclusions",
    "btn_draw_now": "🎲 Run the draw now",
    "btn_delete": "🗑 Delete the game",
    "current_value": "\n\nCurrently: {value}",
    "edit_name_prompt": "Send the new game name.{current}",
    "edit_budget_prompt": (
        "Send the new budget — an average amount or a range, for example <code>50 $</code> "
        "or <code>50-100 €</code>.{current}"
    ),
    "edit_tz_prompt": "Choose the timezone. The draw keeps the same local time.{current}",
    "edit_draw_prompt": "Send the new draw date: <code>DD.MM.YYYY HH:MM</code>.{current}",
    "edit_exchange_prompt": "Send the gift exchange date: <code>DD.MM.YYYY</code>.{current}",
    "btn_clear_exchange": "🗑 Remove the exchange date",
    "edit_max_prompt": (
        "Send the maximum number of participants ({min} to {hard}) or 0 to remove the limit.{current}"
    ),
    "err_max": "Send a number from {min} to {hard}, or 0.",
    "edit_rules_prompt": (
        "Send rules or notes for participants (up to 1000 characters): meeting place, "
        "gift format, etc. Send “-” to clear.{current}"
    ),
    "btn_clear_rules": "🗑 Clear the rules",
    "no_limit": "no limit",
    "edit_locked_after_draw": "The draw has already happened — this setting can't be changed.",
    "err_draw_after_exchange": "The draw can't be after the gift exchange ({exchange}).",
    "game_changed": "✏️ The organizer changed the settings of “{game}”:\n{change}",
    # ----------------------------------------------------------- participants
    "people_title": "👥 <b>Participants of “{name}”</b> ({count})\n\n{list}",
    "people_legend": "\n\n✅ — profile filled in, ⏳ — not yet.",
    "people_kick_hint": "\nTo remove a participant, tap the button with their name.",
    "people_empty": "Nobody has joined yet. Send the invitation to your friends!",
    "kick_confirm": "Remove {name} from the game?",
    "kick_confirm_drawn": "\n\nThe draw has already happened: their Santa will automatically get a new recipient.",
    "btn_kick_confirm": "Yes, remove",
    "kicked_done": "{name} was removed from the game.",
    "you_were_kicked": "The organizer removed you from “{game}”.",
    "owner_participant_left": "🚪 {name} left “{game}”. Participants: {count}.",
    "owner_participant_blocked": "🚫 {name} blocked the bot and is no longer in “{game}”. Participants: {count}.",
    # ------------------------------------------------------------- exclusions
    "excl_title": (
        "🚫 <b>Pair exclusions</b>\n\n"
        "People in the same pair will never give presents to each other — for example, couples "
        "or people who exchange gifts anyway.\n\n{list}"
    ),
    "excl_empty": "No exclusions yet.",
    "btn_excl_add": "➕ Add a pair",
    "excl_pick_first": "Choose the first person of the pair:",
    "excl_pick_second": "Who must not exchange gifts with {name}?",
    "excl_added": "Pair added.",
    "excl_removed": "Pair removed.",
    "excl_exists": "This pair already exists.",
    "excl_need_people": "Exclusions need at least 2 participants.",
    "excl_locked": "Exclusions can't be changed after the draw.",
    # ------------------------------------------------------------------- draw
    "draw_confirm": (
        "Run the draw right now? Nobody will be able to join after it.\n\nParticipants: {count}."
    ),
    "btn_draw_confirm": "🎲 Yes, run it",
    "draw_already": "The draw has already happened.",
    "draw_failed_not_enough": (
        "⚠️ The draw in “{game}” didn't happen: there are {count} participants, but at least {min} "
        "are needed. Invite more people, then run the draw manually or move the date."
    ),
    "draw_failed_impossible": (
        "⚠️ The draw in “{game}” didn't happen: with the current exclusions it's impossible to make "
        "pairs. Remove some exclusions and run the draw again."
    ),
    "draw_failed_error": "⚠️ The draw in “{game}” didn't happen because of an internal error. Please try again.",
    # ----------------------------------------------------------------- delete
    "delete_confirm": "Delete “{name}”? All participants will be notified. This can't be undone.",
    "btn_delete_confirm": "🗑 Yes, delete",
    "game_deleted_owner": "“{name}” was deleted.",
    "game_deleted_notice": "😔 The organizer cancelled “{name}”.",
    # ---------------------------------------------------------- notifications
    "notify_draw_tomorrow": "⏳ The draw in “{game}” is tomorrow at {time}!",
    "notify_draw_tomorrow_profile": "\n\n⚠️ Don't forget to fill in your profile so your Santa knows what to get you.",
    "notify_draw_tomorrow_owner": "⏳ The draw in “{game}” is tomorrow at {time}. Participants: {count}.",
    "notify_draw_tomorrow_owner_low": "\n\n⚠️ The draw needs at least {min} participants — invite more people!",
    "notify_exchange_week": (
        "🎄 One week left until the gift exchange in “{game}” ({date})! "
        "Time to find a present for {recipient} 🎁"
    ),
    "notify_exchange_tomorrow": "🎁 The gift exchange in “{game}” is tomorrow! Don't forget your present for {recipient}.",
    "notify_exchange_today": "🎉 Today is the gift exchange day in “{game}”! Happy holidays! 🎅",
    "notify_exchange_week_plain": "🎄 One week left until the gift exchange in “{game}” ({date})!",
    "notify_exchange_tomorrow_plain": "🎁 The gift exchange in “{game}” is tomorrow!",
    "notify_exchange_today_plain": "🎉 Today is the gift exchange day in “{game}”! Happy holidays! 🎅",
    "reminder_profile": (
        "⏰ You haven't filled in your profile in “{game}” yet. Your Santa needs to know what to get you!"
    ),
    "btn_fill_profile": "📝 Fill in the profile",
    # -------------------------------------------------------------- farewell
    "farewell": (
        "🎄✨ <b>“{game}” has come to an end!</b>\n\n"
        "Thank you for being a Secret Santa! We hope your gift brought a smile "
        "and the one you got warmed your heart.\n\n"
        "The group has been disbanded. Want to play again? Just create a new game. "
        "Happy holidays! ❤️"
    ),
    "farewell_owner": "\n\n👑 And a special thank you for organizing — this celebration wouldn't have happened without you!",
    "farewell_organizer": (
        "🎄✨ <b>“{game}” has come to an end!</b>\n\n"
        "Thank you for giving your close people this celebration 🎅 Without an organizer "
        "there would be no draw and no surprises.\n\n"
        "The group has been disbanded. Want to play again? Just create a new game. "
        "Happy holidays! ❤️"
    ),
}

TEXTS: dict[str, dict[str, str]] = {"ru": RU, "en": EN}


def t(lang: str, key: str, **kwargs: object) -> str:
    table = TEXTS.get(lang) or EN
    template = table.get(key)
    if template is None:
        template = EN.get(key)
    if template is None:
        log.error("Missing text key: %s", key)
        return key
    return template.format(**kwargs) if kwargs else template
