"""Thème « façon Windows 11 » (aspect de sv-ttk) mais RAPIDE.

Construit sur le moteur « clam » de Tk avec quelques petites images OPAQUES (fondues sur le fond) :
cases à cocher bleues, champs / listes / boutons / onglets arrondis. sv-ttk, lui, est 4 à 10 fois
plus lent à dessiner (d'où l'affichage ligne par ligne).

Repris de LX MAPS (tools/ui_theme.py) le 24/11/2026 pour qu'Overlay Condor ait le même aspect.
Clair ou sombre selon le réglage de Windows (windows_dark).
"""
from PIL import Image, ImageDraw, ImageTk


def windows_dark() -> bool:
    """True si Windows est réglé en mode sombre pour les applications (lecture seule)."""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as k:
            return winreg.QueryValueEx(k, "AppsUseLightTheme")[0] == 0
    except OSError:
        return True

PALETTES = {
    False: dict(bg='#fafafa', fg='#1c1c1c', field='#ffffff', border='#d0d0d0', line='#8a8a8a',
                hover='#f0f0f0', press='#e6e6e6', accent='#005fb8', accent_fg='#ffffff',
                sel='#cce4f7', dis='#6e6e6e', muted='#5f5f5f', head='#f3f3f3'),
    True: dict(bg='#1c1c1c', fg='#fafafa', field='#2b2b2b', border='#3d3d3d', line='#9a9a9a',
               hover='#323232', press='#272727', accent='#57c8ff', accent_fg='#000000',
               sel='#264f78', dis='#9d9d9d', muted='#a0a0a0', head='#232323'),
}
S = 4                                                   # sur-échantillonnage pour des bords lisses
GREEN = ('#2ea043', '#3fb950', '#238636')               # repos, survol, appui
ORANGE = '#e07b00'


def _finish(im, bg, size):
    im = im.resize(size, Image.LANCZOS)
    return Image.alpha_composite(Image.new('RGBA', size, bg), im).convert('RGB')


def rounded(w, h, r, fill, outline=None, bg='#000', top_only=False, bottom_line=None, line_w=1):
    """Rectangle arrondi opaque (PIL.Image). bottom_line : couleur d'un trait en bas (style champ Windows 11)."""
    H = h + (r if top_only else 0)
    im = Image.new('RGBA', (w * S, H * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, w * S - 1, H * S - 1], r * S, fill=fill, outline=outline, width=S if outline else 0)
    if bottom_line:
        d.rounded_rectangle([0, (h - line_w) * S - 1, w * S - 1, h * S + r * S], r * S, fill=bottom_line)
        d.rectangle([S, (h - line_w - r) * S, w * S - S - 1, (h - line_w) * S - 1], fill=fill)
    im = im.crop((0, 0, w * S, h * S))
    return _finish(im, bg, (w, h))


def checkbox(size, c, on, hover=False):
    """Case à cocher Windows 11 : contour gris, ou pastille bleue avec coche."""
    im = Image.new('RGBA', (size * S, size * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    box = [S, S, size * S - S - 1, size * S - S - 1]
    if on:
        d.rounded_rectangle(box, 4 * S, fill=c['accent'])
        k = size * S
        d.line([(0.27 * k, 0.52 * k), (0.43 * k, 0.67 * k), (0.73 * k, 0.35 * k)], fill=c['accent_fg'],
               width=int(1.8 * S), joint='curve')
    else:
        d.rounded_rectangle(box, 4 * S, fill=c['hover'] if hover else c['field'], outline=c['line'], width=S)
    return _finish(im, c['bg'], (size, size))


def chevron(c, up=False, size=12):
    im = Image.new('RGBA', (size * S, size * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    k = size * S
    pts = [(0.25 * k, 0.62 * k), (0.5 * k, 0.38 * k), (0.75 * k, 0.62 * k)] if up else \
          [(0.25 * k, 0.38 * k), (0.5 * k, 0.62 * k), (0.75 * k, 0.38 * k)]
    d.line(pts, fill=c['fg'], width=int(1.3 * S), joint='curve')
    return _finish(im, c['field'], (size, size))


INFO_BLUE = ('#0a74da', '#2b8cf0')                     # repos, survol


def info_icon(c, size=18, hover=False):
    """Petit rond bleu avec un « i » blanc (bouton d'aide)."""
    im = Image.new('RGBA', (size * S, size * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    k = size * S
    d.ellipse([S, S, k - S - 1, k - S - 1], fill=INFO_BLUE[1 if hover else 0])
    d.ellipse([0.44 * k, 0.21 * k, 0.56 * k, 0.33 * k], fill='#ffffff')               # point du i
    d.rounded_rectangle([0.445 * k, 0.40 * k, 0.555 * k, 0.78 * k], 0.04 * k, fill='#ffffff')
    return _finish(im, c['bg'], (size, size))


def tkimg(root, pil):
    return ImageTk.PhotoImage(pil, master=root)


def style_theme(root, st, dark):
    c = PALETTES[dark]
    key = 'D' if dark else 'L'
    st.theme_use('clam')
    font = ('Segoe UI', 10)
    st.configure('.', background=c['bg'], foreground=c['fg'], fieldbackground=c['field'], bordercolor=c['border'],
                 darkcolor=c['field'], lightcolor=c['field'], troughcolor=c['bg'], focuscolor=c['bg'],
                 selectbackground=c['sel'], selectforeground=c['fg'], insertcolor=c['fg'], font=font,
                 arrowcolor=c['fg'])
    st.map('.', foreground=[('disabled', c['dis'])])
    cache = root.__dict__.setdefault('_theme_imgs', {})
    if key not in cache:
        I = {}
        I['tab'] = tkimg(root, rounded(40, 34, 6, c['bg'], bg=c['bg'], top_only=True))
        I['tab_h'] = tkimg(root, rounded(40, 34, 6, c['hover'], bg=c['bg'], top_only=True))
        I['tab_s'] = tkimg(root, rounded(40, 34, 6, INFO_BLUE[0], bg=c['bg'], top_only=True))   # onglet actif : bleu
        I['btn'] = tkimg(root, rounded(40, 32, 5, c['field'], outline=c['border'], bg=c['bg']))
        I['btn_h'] = tkimg(root, rounded(40, 32, 5, c['hover'], outline=c['border'], bg=c['bg']))
        I['btn_p'] = tkimg(root, rounded(40, 32, 5, c['press'], outline=c['border'], bg=c['bg']))
        I['fld'] = tkimg(root, rounded(40, 32, 5, c['field'], outline=c['border'], bg=c['bg'], bottom_line=c['line']))
        I['fld_f'] = tkimg(root, rounded(40, 32, 5, c['field'], outline=c['border'], bg=c['bg'],
                                         bottom_line=c['accent'], line_w=2))
        I['fld_h'] = tkimg(root, rounded(40, 32, 5, c['hover'], outline=c['border'], bg=c['bg'], bottom_line=c['line']))
        # boutons d'état : vert = changement à appliquer, orange = en cours
        I['g'] = tkimg(root, rounded(40, 32, 5, GREEN[0], bg=c['bg']))
        I['g_h'] = tkimg(root, rounded(40, 32, 5, GREEN[1], bg=c['bg']))
        I['g_p'] = tkimg(root, rounded(40, 32, 5, GREEN[2], bg=c['bg']))
        I['o'] = tkimg(root, rounded(40, 32, 5, ORANGE, bg=c['bg']))
        I['a'] = tkimg(root, rounded(40, 32, 5, INFO_BLUE[0], bg=c['bg']))     # bouton principal (bleu)
        I['a_h'] = tkimg(root, rounded(40, 32, 5, INFO_BLUE[1], bg=c['bg']))
        I['info'] = tkimg(root, info_icon(c))
        I['info_h'] = tkimg(root, info_icon(c, hover=True))
        I['chk0'] = tkimg(root, checkbox(20, c, False))
        I['chk0_h'] = tkimg(root, checkbox(20, c, False, hover=True))
        I['chk1'] = tkimg(root, checkbox(20, c, True))
        I['down'] = tkimg(root, chevron(c))
        I['up'] = tkimg(root, chevron(c, up=True))
        st.element_create(f'Tab{key}', 'image', I['tab'], ('selected', I['tab_s']), ('active', I['tab_h']),
                          border=(8, 8, 8, 2), sticky='nsew')
        st.element_create(f'Btn{key}', 'image', I['btn'], ('pressed', I['btn_p']), ('active', I['btn_h']),
                          border=7, sticky='nsew')
        st.element_create(f'BtnG{key}', 'image', I['g'], ('pressed', I['g_p']), ('active', I['g_h']),
                          border=7, sticky='nsew')
        st.element_create(f'BtnO{key}', 'image', I['o'], border=7, sticky='nsew')
        st.element_create(f'BtnA{key}', 'image', I['a'], ('active', I['a_h']), border=7, sticky='nsew')
        st.element_create(f'Fld{key}', 'image', I['fld'], ('focus', I['fld_f']), ('active', I['fld_h']),
                          border=7, sticky='nsew')
        st.element_create(f'Chk{key}', 'image', I['chk0'], ('selected', I['chk1']), ('active', I['chk0_h']),
                          sticky='')
        st.element_create(f'Down{key}', 'image', I['down'], sticky='')
        st.element_create(f'Up{key}', 'image', I['up'], sticky='')
        cache[key] = I
    st.layout('TNotebook', [('Notebook.client', {'sticky': 'nsew'})])
    st.layout('TNotebook.Tab', [(f'Tab{key}', {'sticky': 'nsew', 'children': [
        ('Notebook.padding', {'side': 'top', 'sticky': 'nsew', 'children': [
            ('Notebook.label', {'side': 'top', 'sticky': ''})]})]})])
    st.layout('TButton', [(f'Btn{key}', {'sticky': 'nsew', 'children': [
        ('Button.padding', {'sticky': 'nsew', 'children': [('Button.label', {'sticky': 'nsew'})]})]})])
    for name, el in (('Pending.TButton', f'BtnG{key}'), ('Busy.TButton', f'BtnO{key}'),
                     ('Accent.TButton', f'BtnA{key}')):
        st.layout(name, [(el, {'sticky': 'nsew', 'children': [
            ('Button.padding', {'sticky': 'nsew', 'children': [('Button.label', {'sticky': 'nsew'})]})]})])
        st.configure(name, foreground='#ffffff', padding=(14, 6), anchor='center')
        st.map(name, foreground=[('disabled', '#ffffff')])
    st.layout('TCheckbutton', [('Checkbutton.padding', {'sticky': 'nsew', 'children': [
        (f'Chk{key}', {'side': 'left', 'sticky': ''}),
        ('Checkbutton.label', {'side': 'left', 'sticky': 'nsew'})]})])
    st.layout('TEntry', [(f'Fld{key}', {'sticky': 'nsew', 'children': [
        ('Entry.padding', {'sticky': 'nsew', 'children': [('Entry.textarea', {'sticky': 'nsew'})]})]})])
    st.layout('TCombobox', [(f'Fld{key}', {'sticky': 'nsew', 'children': [
        (f'Down{key}', {'side': 'right', 'sticky': ''}),
        ('Combobox.padding', {'expand': '1', 'sticky': 'nsew', 'children': [
            ('Combobox.textarea', {'sticky': 'nsew'})]})]})])
    st.layout('TSpinbox', [(f'Fld{key}', {'sticky': 'nsew', 'children': [
        ('null', {'side': 'right', 'sticky': '', 'children': [
            ('Spinbox.uparrow', {'side': 'top', 'sticky': 'e'}),
            ('Spinbox.downarrow', {'side': 'bottom', 'sticky': 'e'})]}),
        ('Spinbox.padding', {'sticky': 'nsew', 'children': [('Spinbox.textarea', {'sticky': 'nsew'})]})]})])
    st.configure('TNotebook', background=c['bg'], borderwidth=0, tabmargins=(0, 2, 0, 0))
    st.configure('TNotebook.Tab', padding=(18, 7), foreground=c['fg'])
    # onglet actif : texte blanc sur bleu ; pas d'agrandissement de l'onglet actif (même taille pour tous)
    st.map('TNotebook.Tab', foreground=[('selected', '#ffffff'), ('!selected', c['dis'])],
           expand=[('selected', (0, 0, 0, 0))], padding=[])
    st.configure('TButton', padding=(14, 6), anchor='center')
    st.configure('TCheckbutton', padding=(2, 4), background=c['bg'])
    st.map('TCheckbutton', background=[('active', c['bg'])])
    for w in ('TEntry', 'TCombobox', 'TSpinbox'):
        st.configure(w, padding=(8, 5, 6, 5), foreground=c['fg'], fieldbackground=c['field'],
                     background=c['field'], arrowsize=11)
        st.map(w, foreground=[('readonly', c['fg'])], fieldbackground=[('readonly', c['field'])])
    st.configure('TSpinbox', arrowcolor=c['fg'], bordercolor=c['field'], lightcolor=c['field'],
                 darkcolor=c['field'], background=c['field'])
    st.map('TSpinbox', background=[('active', c['hover'])])
    st.configure('TScrollbar', background=c['hover'], troughcolor=c['bg'], bordercolor=c['bg'],
                 lightcolor=c['hover'], darkcolor=c['hover'], arrowcolor=c['dis'], gripcount=0)
    st.map('TScrollbar', background=[('active', c['border'])])
    st.configure('Muted.TLabel', foreground=c['muted'])
    st.configure('Title.TLabel', font=('Segoe UI', 10, 'bold'))
    root.configure(bg=c['bg'])
    root.option_add('*TCombobox*Listbox.background', c['field'])
    root.option_add('*TCombobox*Listbox.foreground', c['fg'])
    root.option_add('*TCombobox*Listbox.selectBackground', c['accent'])
    root.option_add('*TCombobox*Listbox.selectForeground', c['accent_fg'])
    root.option_add('*TCombobox*Listbox.font', font)
    root.option_add('*TCombobox*Listbox.relief', 'flat')
    return c
