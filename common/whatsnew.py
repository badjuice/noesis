"""The short changelog shown inside the app (sidebar version → "What's new").

Kept brief on purpose: a few plain-language lines per version, for the people using the app.
The full technical list is in CHANGELOG.md. Newest version first; add a new entry on every release.

Each note is (kind, Portuguese, English), where kind is one of KINDS.
"""
from django.utils.translation import gettext_lazy as _

# Shown in this order, each with its own icon and color (see templates/whats_new.html).
KINDS = {
    "added": {"label": _("Added"), "icon": "plus"},
    "changed": {"label": _("Changed"), "icon": "refresh"},
    "removed": {"label": _("Removed"), "icon": "minus"},
    "fixed": {"label": _("Fixed"), "icon": "wrench"},
}

RELEASES = [
    {
        "version": "0.2.1",
        "date": "2026-12-18",
        "notes": [
            ("added", "A pesquisa no topo encontra também artigos, contactos e equipamentos. Escrever T-0003 e premir Enter abre o ticket; a tecla / leva à pesquisa.",
             "The search at the top also finds articles, contacts and equipment. Typing T-0003 and pressing Enter opens the ticket; the / key jumps to the search."),
            ("added", "Na página do ticket, “Atribuir a mim” ou “Remover técnico”. Cada mudança fica no registo de trabalho.",
             "On the ticket page, “Assign to me” or “Unassign”. Each change is noted in the work log."),
            ("added", "As caixas das listas de verificação marcam-se com um clique e ficam guardadas no texto.",
             "Checklist boxes can be ticked with a click, and stay ticked in the text."),
            ("fixed", "No telemóvel, um nome longo já não alarga o painel para lá do ecrã.",
             "On a phone, a long name no longer makes the dashboard wider than the screen."),
            ("fixed", "A contagem na barra lateral aparece só em Lembretes.",
             "The count in the sidebar shows only on Reminders."),
        ],
    },
    {
        "version": "0.2.0",
        "date": "2026-12-18",
        "notes": [
            ("added", "Base de conhecimento: escreva uma solução uma vez e encontre-a de novo. “Transformar em artigo” num ticket já traz o problema, os passos e as observações.",
             "Knowledge base: write a fix once and find it again. “Turn into article” on a ticket brings the problem, the steps and the observations."),
            ("added", "Os tickets sugerem artigos do mesmo modelo ou tipo de solicitação.",
             "Tickets suggest articles for the same model or type of request."),
            ("added", "Barra de formatação em todos os campos de texto: títulos, negrito, itálico, listas, listas de verificação, ligações e menções de tickets.",
             "A formatting bar on every text field: headings, bold, italic, lists, checklists, links and ticket mentions."),
            ("added", "Cada ticket mostra onde foi mencionado (#T-0001).",
             "Each ticket shows where it was mentioned (#T-0001)."),
            ("added", "Lembretes, também a partir de um ticket. Os que chegam à hora aparecem no painel e na barra lateral.",
             "Reminders, also from a ticket. The ones that are due show on the dashboard and in the sidebar."),
            ("added", "O painel mostra os tickets com estrela.",
             "The dashboard shows your starred tickets."),
        ],
    },
    {
        "version": "0.1.5",
        "date": "2026-12-18",
        "notes": [
            ("added", "Ao escrever um ticket, a pesquisa de contactos mostra-os todos logo ao clicar; escrever um nome já guardado preenche o resto.",
             "On the ticket form, the contact search lists everyone as soon as you click; typing a saved name fills in the rest."),
            ("added", "Escolher um equipamento preenche quem o usa, e departamento, cargo, marca, modelo e local sugerem valores já usados.",
             "Picking a device fills in who uses it, and department, role, brand, model and location suggest values used before."),
            ("added", "“Reutilizar texto” no registo de trabalho e nas observações: insira algo que já escreveu antes.",
             "“Reuse text” in the work log and observations: insert something you wrote before."),
            ("added", "Mais filtros na lista de tickets: solicitante, equipamento, técnico e datas, com o número de tickets encontrados.",
             "More filters on the ticket list: requester, equipment, technician and dates, with the number of tickets found."),
            ("changed", "Aspeto novo e mais calmo; a página e o formulário do ticket seguem as secções numeradas da ficha em papel.",
             "A new, quieter look; the ticket page and form follow the numbered sections of the paper form."),
            ("changed", "A ficha impressa segue a ficha oficial em papel.",
             "The printed form follows the official paper form."),
            ("fixed", "No painel, os tickets críticos aparecem primeiro.",
             "On the dashboard, critical tickets come first."),
        ],
    },
    {
        "version": "0.1.4",
        "date": "2026-12-17",
        "notes": [
            ("changed", "As novidades estão agora separadas em Adicionado, Alterado, Removido e Corrigido.",
             "What's new is now grouped into Added, Changed, Removed and Fixed."),
        ],
    },
    {
        "version": "0.1.3",
        "date": "2026-12-17",
        "notes": [
            ("changed", "O tema de cores e o modo claro / escuro escolhem-se nas Preferências e mudam logo ao clicar.",
             "The color theme and light / dark are chosen in Preferences and change as soon as you click."),
            ("removed", "O botão claro / escuro saiu da barra de cima.",
             "The light / dark button left the top bar."),
        ],
    },
    {
        "version": "0.1.2",
        "date": "2026-12-17",
        "notes": [
            ("added", "Pode entrar com o e-mail ou com o nome de utilizador.",
             "Log in with your e-mail or your username."),
            ("added", "Clique no seu nome, em baixo à esquerda, para Preferências, palavra-passe, Novidades e Sair.",
             "Click your name at the bottom left for Preferences, password, What's new and Log out."),
            ("changed", "Ícones novos, cores de estado mais claras (os resultados finais ficam preenchidos) e avisos coloridos.",
             "New icons, clearer status colors (final results are filled) and colored notices."),
            ("removed", "A escolha de tema e o botão Sair saíram da barra de cima.",
             "The theme choice and the Log out button left the top bar."),
            ("fixed", "Os itens da barra lateral já não são cortados nem aparecem todos selecionados.",
             "Sidebar items are no longer cut off or all shown as selected."),
        ],
    },
    {
        "version": "0.1.1",
        "date": "2026-12-17",
        "notes": [
            ("added", "Página “Novidades”: clique no número da versão, no canto inferior esquerdo.",
             "“What's new” page: click the version number at the bottom left."),
        ],
    },
    {
        "version": "0.1.0",
        "date": "2026-12-17",
        "notes": [
            ("added", "Tickets que seguem a Ficha de Assistência Técnica, do pedido à ficha assinada.",
             "Tickets that follow the Ficha de Assistência Técnica, from request to signed form."),
            ("added", "Registo de trabalho por ticket, com tempo gasto, capturas de ecrã e ligações #T-0001.",
             "Work log per ticket, with time spent, screenshots and #T-0001 links."),
            ("added", "Resolvido, Não resolvido e Substituição necessária fecham o ticket; trabalho posterior vai num ticket relacionado.",
             "Solved, Unsolved and Replacement necessary close the ticket; later work goes in a related ticket."),
            ("added", "Ficha pronta a imprimir ou guardar em PDF; depois anexe a cópia assinada.",
             "Form ready to print or save as PDF; then attach the signed copy."),
            ("added", "Contactos e inventário: escolha uma pessoa ou equipamento ao criar o ticket, ou escreva-os e ficam guardados.",
             "Contacts and inventory: pick a person or device when creating a ticket, or type them in and they're saved."),
            ("added", "Filtros (meus, sem técnico, com estrela, falta ficha assinada…) e pesquisa por código, nome ou N.º Património.",
             "Filters (mine, unassigned, starred, needs signed form…) and search by code, name or N.º Património."),
            ("added", "Português e inglês, dois temas de cores e modo claro / escuro.",
             "Portuguese and English, two color themes and light / dark mode."),
        ],
    },
]


def releases(language):
    """Releases for the page: notes grouped by kind, in KINDS order, in the given language."""
    col = 2 if (language or "").startswith("en") else 1
    out = []
    for r in RELEASES:
        groups = []
        for kind, meta in KINDS.items():
            notes = [n[col] for n in r["notes"] if n[0] == kind]
            if notes:
                groups.append({"kind": kind, "label": meta["label"], "icon": meta["icon"], "notes": notes})
        out.append({"version": r["version"], "date": r["date"], "groups": groups})
    return out
