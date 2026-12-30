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
        "version": "0.19.0",
        "date": "2026-12-30",
        "notes": [
            ("changed", "Permissões em interruptores, para cada técnico: Ver, Adicionar, Alterar e Apagar.",
             "Permissions as switches, for each technician: See, Add, Change and Delete."),
            ("changed", "Técnicos mais arrumados, com o e-mail e emblemas coloridos; cada grupo das Preferências com a sua cor.",
             "Technicians laid out with room, their e-mail and coloured badges; each Preferences group in its own colour."),
            ("fixed", "O botão de escolher ficheiro da cópia completa já não tem um espaço à esquerda.",
             "The choose-file button of the complete copy no longer has a gap on its left."),
        ],
    },
    {
        "version": "0.18.0",
        "date": "2026-12-30",
        "notes": [
            ("added", "Novos temas: Oceano, Floresta, Pôr do sol, Uva, Grafite, Canalizador e Hacker; e o modo AMOLED, preto puro.",
             "New themes: Ocean, Forest, Sunset, Grape, Graphite, Plumber and Hacker; and the AMOLED mode, pure black."),
            ("added", "Visão geral: linhas, colunas ou área; barras ou anel; e quando chegam os tickets, por dia e hora. Os gráficos usam as cores do tema.",
             "Overview: lines, columns or area; bars or ring; and when tickets arrive, by day and hour. Charts use the theme's colours."),
        ],
    },
    {
        "version": "0.17.0",
        "date": "2026-12-30",
        "notes": [
            ("added", "Visão geral: estatísticas por período, com tickets abertos e fechados ao longo do tempo, por tipo, departamento, equipamento, resultado e técnico.",
             "Overview: statistics by period, with tickets opened and closed over time, by type, department, device, result and technician."),
        ],
    },
    {
        "version": "0.16.0",
        "date": "2026-12-30",
        "notes": [
            ("added", "O registo de trabalho mostra sozinho as alterações: campos (antes → depois), ligações, ficheiros, artigos e o resultado, cada tipo com o seu ícone e cor.",
             "The work log shows changes by itself: fields (before → after), links, files, articles and the result, each kind with its own icon and colour."),
            ("added", "“Só escritos” no registo esconde as entradas automáticas.",
             "“Only written” in the log hides the automatic entries."),
        ],
    },
    {
        "version": "0.15.0",
        "date": "2026-12-30",
        "notes": [
            ("added", "Mais segurança para abrir o Noesis à internet: depois de várias palavras-passe erradas, a entrada fica em pausa por 15 minutos.",
             "Safer to open Noesis to the internet: after several wrong passwords, logging in pauses for 15 minutes."),
        ],
    },
    {
        "version": "0.14.0",
        "date": "2026-12-30",
        "notes": [
            ("added", "Acesso só de ver: vê tudo, e não acrescenta, altera nem apaga nada.",
             "View-only access: sees everything, and adds, changes and deletes nothing."),
            ("added", "Preferências → Técnicos: ver quem pode entrar, mudar o acesso de cada um, desligar uma conta, dar-lhe uma nova palavra-passe, e adicionar técnicos.",
             "Preferences → Technicians: see who can log in, change each one's access, turn an account off, give it a new password, and add technicians."),
        ],
    },
    {
        "version": "0.13.0",
        "date": "2026-12-30",
        "notes": [
            ("added", "Acesso honorário: uma conta que vê tudo e acrescenta coisas novas, mas não altera nem apaga o que já existe.",
             "Honorary access: an account that sees everything and adds new things, but changes and deletes nothing that exists."),
            ("changed", "Ligar um ticket como “Resolve” já não tira a ligação “Seguimento de” entre os mesmos tickets.",
             "Linking a ticket as “Solves” no longer removes a “Follow-up of” link between the same tickets."),
            ("changed", "Enquanto uma página carrega, a anterior já não se desloca nem responde a toques.",
             "While a page loads, the one being left no longer scrolls or responds."),
        ],
    },
    {
        "version": "0.12.2",
        "date": "2026-12-30",
        "notes": [
            ("changed", "O ícone do separador e da aplicação instalada é o ticket em roxo e dourado.",
             "The tab icon and the installed app's icon are the ticket in purple and gold."),
        ],
    },
    {
        "version": "0.12.1",
        "date": "2026-12-30",
        "notes": [
            ("changed", "No telemóvel: uma barra para saltar para a ficha, os ficheiros e o registo de trabalho; o inventário dá mais espaço aos nomes; títulos do painel em duas linhas; toque longo num texto cortado mostra-o inteiro.",
             "On a phone: a bar to jump to the form, the files and the work log; more room for names in the inventory; dashboard titles on two lines; a long press on cut-off text shows it whole."),
        ],
    },
    {
        "version": "0.12.0",
        "date": "2026-12-30",
        "notes": [
            ("added", "Cópia completa: tudo num ficheiro, contas incluídas, para passar o Noesis para outro computador ou voltar atrás.",
             "Complete copy: everything in one file, accounts included, to move Noesis to another computer or go back."),
            ("added", "Preferências em grupos com um menu ao lado, e novas: a página onde a aplicação abre, o técnico e a prioridade de um ticket novo, quanto tempo dura a sessão e terminar a sessão nos outros aparelhos.",
             "Preferences in groups with a side menu, and new ones: the page the app opens on, a new ticket's technician and priority, how long a login lasts, and logging out other devices."),
            ("changed", "Melhor no telemóvel: nomes de ficheiros em duas linhas, deslizar no visualizador para mudar de ficheiro.",
             "Better on a phone: file names on two lines, swipe in the viewer to change file."),
        ],
    },
    {
        "version": "0.11.0",
        "date": "2026-12-30",
        "notes": [
            ("added", "Instalar o Noesis como uma aplicação (no telemóvel ou no computador), quando aberto por HTTPS.",
             "Install Noesis as an app (on a phone or a computer), when opened over HTTPS."),
            ("added", "Um ecrã de espera com o logótipo quando uma página demora a abrir.",
             "A waiting screen with the logo when a page takes a while to open."),
            ("added", "Estilos para quem não tem fotografia: iniciais coloridas, num degradê ou monocromáticas, um padrão gerado, formas geométricas ou caras em píxeis.",
             "Styles for people without a photo: coloured, gradient or monochrome initials, a generated pattern, geometric shapes or pixel faces."),
            ("changed", "No telemóvel, o menu lateral desliza por cima da página e fecha-se com um toque fora, um deslize ou o X.",
             "On a phone, the side menu slides over the page and closes with a tap outside, a swipe or the X."),
            ("changed", "Muito mais rápido no telemóvel: as fotografias da lista de ficheiros são cópias pequenas, e as páginas vão comprimidas.",
             "Much faster on a phone: photos in the file list are small copies, and pages are sent compressed."),
        ],
    },
    {
        "version": "0.10.0",
        "date": "2026-12-30",
        "notes": [
            ("added", "Um texto cortado com reticências mostra-se inteiro ao passar o rato por cima, em toda a aplicação.",
             "Text cut short with an ellipsis shows whole when the pointer rests on it, across the app."),
            ("added", "Pousar o rato numa miniatura mostra uma pré-visualização: a fotografia, a primeira página de um PDF ou documento, ou o início de um texto.",
             "Resting the pointer on a thumbnail shows a preview: the photo, the first page of a PDF or document, or the start of a text."),
            ("changed", "O número de um ficheiro no grupo diz “3 de 14” e vem antes do nome.",
             "A file's number in its group reads “3 of 14” and comes before its name."),
            ("removed", "A dica “Abrir o ficheiro” em cada ficheiro.",
             "The “Open the file” hint on every file."),
        ],
    },
    {
        "version": "0.9.0",
        "date": "2026-12-30",
        "notes": [
            ("added", "No visualizador: botões grandes de anterior e seguinte nos lados, e uma fila de miniaturas numeradas para saltar entre ficheiros.",
             "In the viewer: large previous and next buttons on the sides, and a row of numbered thumbnails to jump between files."),
            ("added", "“Recolher tudo” nos ficheiros de um ticket.",
             "“Collapse all” for a ticket's files."),
            ("changed", "Cada grupo de ficheiros tem a sua cor, com uma barra ao lado, para se ver melhor ao percorrer a página.",
             "Each group of files has its own colour, with a bar on its side, so it stands out while scrolling."),
        ],
    },
    {
        "version": "0.8.1",
        "date": "2026-12-30",
        "notes": [
            ("changed", "O lugar de um ficheiro no grupo (“Grupo 2 · Ficheiro 3 de 5”) aparece num distintivo, mais fácil de ver.",
             "A file's place in its group (“Group 2 · File 3 of 5”) is in a badge, easier to spot."),
        ],
    },
    {
        "version": "0.8.0",
        "date": "2026-12-30",
        "notes": [
            ("added", "Procurar nos ficheiros de um ticket, e vê-los como cartões ou como uma lista compacta.",
             "Search the files of a ticket, and show them as cards or as a compact list."),
            ("added", "A secção dos ficheiros e cada grupo podem ser recolhidos; os grupos são numerados (“Grupo 2 · Ficheiro 3 de 5”).",
             "The files section and each group can be collapsed; groups are numbered (“Group 2 · File 3 of 5”)."),
            ("added", "Os links “Voltar a…” mostram o ícone da secção.",
             "The “Back to…” links show the section's icon."),
            ("changed", "Separar um grupo pede confirmação.",
             "Separating a group asks first."),
            ("changed", "A data em que um ficheiro foi anexado segue o formato numérico das Preferências.",
             "The date a file was attached follows the numeric format in Preferences."),
        ],
    },
    {
        "version": "0.7.0",
        "date": "2026-12-30",
        "notes": [
            ("added", "“Também interveio”: outros técnicos que trabalharam num ticket, como um estagiário. Só na aplicação, não na ficha impressa.",
             "“Also took part”: other technicians who worked on a ticket, such as an intern. In the app only, not on the printed form."),
        ],
    },
    {
        "version": "0.6.1",
        "date": "2026-12-30",
        "notes": [
            ("fixed", "Em “Mais informações”, o nome original de uma fotografia é o nome com que foi anexada.",
             "In “More info”, a picture's original name is the name it was attached with."),
        ],
    },
    {
        "version": "0.6.0",
        "date": "2026-12-30",
        "notes": [
            ("added", "Os grupos de ficheiros podem ter um nome, dado ao anexar ou mudado depois com o lápis.",
             "Groups of files can have a name, given when attaching or changed later with the pencil."),
        ],
    },
    {
        "version": "0.5.1",
        "date": "2026-12-30",
        "notes": [
            ("fixed", "Em “Mais informações”, o programa que fez um PDF já aparece por inteiro.",
             "In “More info”, the program that made a PDF now shows in full."),
        ],
    },
    {
        "version": "0.5.0",
        "date": "2026-12-30",
        "notes": [
            ("added", "Os ficheiros de um ticket mudam de ordem: arraste-os pela pega, ou use ↑ ↓.",
             "A ticket's files change order: drag them by the grip, or use ↑ ↓."),
            ("added", "Os ficheiros podem mudar de nome e ter uma descrição; o nome original fica guardado.",
             "Files can be renamed and described; the original name is kept."),
            ("added", "Ao anexar vários ficheiros, junte os que quiser em grupos e deixe os outros soltos.",
             "When attaching several files, put the ones you want in groups and leave the others single."),
            ("added", "“Mais informações” no visualizador: nomes, datas, tamanho, páginas, câmara, duração…",
             "“More info” in the viewer: names, dates, size, pages, camera, length…"),
            ("added", "Os tickets ligados aparecem no topo do ticket, cada tipo de ligação com o seu ícone.",
             "Linked tickets show at the top of a ticket, each kind of link with its own icon."),
            ("added", "Página de Créditos.", "A Credits page."),
            ("changed", "Os valores desatualizados leem-se melhor, e o botão Guardar das Preferências fica sempre à vista.",
             "Outdated values read more clearly, and the Save button in Preferences stays in view."),
            ("changed", "Os filtros têm ícones e “Limpar filtros” é um botão.",
             "Filters have icons and “Clear filters” is a button."),
        ],
    },
    {
        "version": "0.4.0",
        "date": "2026-12-30",
        "notes": [
            ("added", "Ficheiros do Word, Excel e PowerPoint abrem dentro da aplicação, como os PDF e as imagens.",
             "Word, Excel and PowerPoint files open inside the app, like PDFs and pictures."),
            ("added", "Vários ficheiros de uma vez podem ir como um grupo, numerados “ficheiro 1 de 3”.",
             "Several files at once can go as a group, numbered “file 1 of 3”."),
            ("added", "Etiquetas nos ficheiros e nos grupos, cada uma com a sua cor, sugerida ou escolhida.",
             "Tags on files and groups, each in a colour of its own, suggested or chosen."),
            ("changed", "Num ticket, o valor que mudou desde então troca no mesmo lugar ao pousar o cursor no relógio ao lado.",
             "On a ticket, a value that has changed since swaps in place when the pointer rests on the clock beside it."),
            ("changed", "“Neste ticket / Agora”, a vista dos editores, “Mostrar arquivados” e as preferências dos telefones são interruptores.",
             "“On this ticket / Now”, the editors’ view, “Show archived” and the phone preferences are switches."),
            ("changed", "“Mais filtros” abre logo por baixo do botão, ligado a ele.",
             "“More filters” opens right under its button, joined to it."),
            ("changed", "O filtro do resultado começa em “Qualquer estado”.",
             "The result filter starts at “Any status”."),
            ("fixed", "Depois de adicionar um registo na vista Markdown, o editor já fica vazio.",
             "After adding a work log entry in the Markdown view, the editor empties."),
        ],
    },
    {
        "version": "0.3.0",
        "date": "2026-12-30",
        "notes": [
            ("added", "Os ficheiros anexados abrem dentro da aplicação: PDF, imagens, vídeo, som e texto. As setas ← → passam de um ficheiro para o outro.",
             "Attached files open inside the app: PDFs, pictures, video, sound and text. The ← → keys step from one file to the next."),
            ("added", "Num ticket antigo, o que mudou desde então no contacto ou no equipamento aparece marcado. Um botão alterna entre “Neste ticket” e “Agora”.",
             "On an older ticket, whatever has changed since in the contact or the device is marked. A switch toggles between “On this ticket” and “Now”."),
            ("added", "Ligação “Resolve T-0014”: fecha esse ticket como resolvido, com a data de fecho deste.",
             "A “Solves T-0014” link closes that ticket as solved, with this ticket’s closing date."),
            ("added", "Exportar e importar: uma cópia de segurança (.zip) com tudo, ou uma folha de cálculo. Os contactos e o inventário também se importam de uma folha.",
             "Export and import: a backup (.zip) with everything, or a spreadsheet. Contacts and inventory can be imported from a spreadsheet too."),
            ("added", "As listas mostram-se em tabela ou em cartões, e os cartões ordenam-se como se quiser.",
             "Lists show as a table or as cards, and the cards can be sorted any way you like."),
            ("added", "Prefixo das extensões (333): aparecem como 333 40 23, copiam-se inteiras e, se quiser, com o indicativo (+238).",
             "Extension prefix (333): extensions show as 333 40 23, copy whole, and can carry the country code (+238)."),
            ("added", "Atalhos de teclado (prima ? para os ver) e dicas ao passar o rato pelos botões.",
             "Keyboard shortcuts (press ? to see them) and hints when the pointer rests on a button."),
            ("added", "O modo Markdown dos editores mostra o texto formatado enquanto se escreve, com mais formatação: títulos, riscado, linhas e blocos de código.",
             "The editors’ Markdown view shows the formatting as you type, with more of it: headings, strikethrough, lines and code blocks."),
            ("added", "Passar o rato por um ticket mostra-o em resumo.",
             "Resting the pointer on a ticket shows a summary of it."),
            ("added", "Preferências de data e hora, um calendário em cada campo de data, e recorte da foto de perfil.",
             "Date and time preferences, a date picker on every date field, and a crop for the profile photo."),
            ("added", "Equipamentos pessoais, alcunhas para equipamentos e ordenar a lista de tickets por coluna.",
             "Personal devices, aliases for equipment, and sorting the ticket list by column."),
            ("changed", "Anexar ficheiros: duas caixas claras. Escolher ou largar os ficheiros envia-os logo, vários de uma vez.",
             "Attaching files: two clear boxes. Choosing or dropping files sends them at once, several at a time."),
            ("changed", "O registo de trabalho diz o resultado anterior e o novo: “Parcialmente resolvido → Pendente”.",
             "The work log gives the previous result and the new one: “Partially solved → Pending”."),
            ("changed", "Cores e ícones por tipo de coisa, botões de copiar fáceis de ver, e listas cujo topo fica no ecrã ao descer.",
             "Colours and icons for each kind of thing, copy buttons that are easy to spot, and list headers that stay in view as you scroll."),
            ("fixed", "Dois números na mesma caixa (“4009 / 4015”) aparecem separados, cada um com o seu botão de copiar.",
             "Two numbers in one box (“4009 / 4015”) show separately, each with its own copy button."),
            ("fixed", "Mudar entre tabela e cartões já não faz a página saltar, e os cartões ficam alinhados.",
             "Switching between table and cards no longer makes the page jump, and the cards line up."),
            ("fixed", "Voltar atrás mostra a página atualizada, e um formulário de uma página antiga já não dá “Forbidden (403)”.",
             "Going back shows the page as it is now, and a form sent from an old page no longer shows “Forbidden (403)”."),
        ],
    },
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
