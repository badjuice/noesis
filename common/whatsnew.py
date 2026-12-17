"""The short changelog shown inside the app (sidebar version → "What's new").

Kept brief on purpose: a few lines per version, in plain words, for the people using the app.
The full technical list is in CHANGELOG.md. Newest version first; add a new entry on every release.
"""

RELEASES = [
    {
        "version": "0.1.3",
        "date": "2026-12-17",
        "pt": ["O modo claro / escuro passou para as Preferências, ao lado do tema de cores; ambos mudam logo ao clicar."],
        "en": ["Light / dark moved to Preferences, next to the color theme; both change as soon as you click."],
    },
    {
        "version": "0.1.2",
        "date": "2026-12-17",
        "pt": [
            "Pode entrar com o e-mail ou com o nome de utilizador.",
            "Clique no seu nome, em baixo à esquerda, para Preferências, palavra-passe e Sair.",
            "Ícones novos, cores de estado mais claras (os resultados finais ficam preenchidos) e avisos coloridos.",
            "O tema de cores passou para as Preferências.",
        ],
        "en": [
            "Log in with your e-mail or your username.",
            "Click your name at the bottom left for Preferences, password and Log out.",
            "New icons, clearer status colors (final results are filled) and colored notices.",
            "The color theme moved to Preferences.",
        ],
    },
    {
        "version": "0.1.1",
        "date": "2026-12-17",
        "pt": [
            "Nova página “Novidades”: clique no número da versão, no canto inferior esquerdo.",
        ],
        "en": [
            "New “What's new” page: click the version number at the bottom left.",
        ],
    },
    {
        "version": "0.1.0",
        "date": "2026-12-17",
        "pt": [
            "Primeira versão: tickets que seguem a Ficha de Assistência Técnica, do pedido à ficha assinada.",
            "Registo de trabalho por ticket, com tempo gasto, capturas de ecrã e ligações #T-0001.",
            "Resolvido, Não resolvido e Substituição necessária fecham o ticket; trabalho posterior vai num ticket relacionado.",
            "Ficha pronta a imprimir ou guardar em PDF; depois anexe a cópia assinada.",
            "Contactos e inventário: escolha uma pessoa ou equipamento ao criar o ticket, ou escreva-os e ficam guardados.",
            "Filtros (meus, sem técnico, com estrela, falta ficha assinada…) e pesquisa por código, nome ou N.º Património.",
            "Português e inglês, dois temas de cores e modo claro / escuro.",
        ],
        "en": [
            "First version: tickets that follow the Ficha de Assistência Técnica, from request to signed form.",
            "Work log per ticket, with time spent, screenshots and #T-0001 links.",
            "Solved, Unsolved and Replacement necessary close the ticket; later work goes in a related ticket.",
            "Form ready to print or save as PDF; then attach the signed copy.",
            "Contacts and inventory: pick a person or device when creating a ticket, or type them in and they're saved.",
            "Filters (mine, unassigned, starred, needs signed form…) and search by code, name or N.º Património.",
            "Portuguese and English, two color themes and light / dark mode.",
        ],
    },
]


def releases(language):
    lang = "en" if (language or "").startswith("en") else "pt"
    return [{"version": r["version"], "date": r["date"], "notes": r[lang]} for r in RELEASES]
