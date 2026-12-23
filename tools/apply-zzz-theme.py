#!/usr/bin/env python3
"""Apply the bundled Zenless Zone Zero theme integration to a PhoneBox checkout.

Usage: python3 tools/apply-zzz-theme.py [PHONEBOX_ROOT]

The payload android/app/src/main/assets/www/zzz-pages.js must already exist in PHONEBOX_ROOT
(tools/build-zzz-pages.py generates it before this script runs).
Designed for upstream PhoneBox 0.13.0 (December 2026) and later. The script is idempotent
and fails loudly if an anchor moved in a newer upstream revision.
"""
import re
import sys
from pathlib import Path

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parents[1]).resolve()
WWW = ROOT / 'android/app/src/main/assets/www'


def read(rel):
    return (ROOT / rel).read_text(encoding='utf-8')


def write(rel, text):
    (ROOT / rel).write_text(text, encoding='utf-8')
    print('patched', rel)


def replace_once(rel, old, new, already=None):
    text = read(rel)
    if (already is not None and already in text) or new in text:
        return
    if old not in text:
        raise SystemExit(f'anchor not found in {rel}:\n{old[:240]}')
    write(rel, text.replace(old, new, 1))


def main():
    if not (WWW / 'zzz-pages.js').exists():
        raise SystemExit('missing android/app/src/main/assets/www/zzz-pages.js — build it with tools/build-zzz-pages.py first')

    # ---- main.js: import, local override, ZZZ layout, overview toggle
    replace_once(
        'android/app/src/main/assets/www/main.js',
        "import './appearance.js';\n",
        "import './appearance.js';\nimport { ZZZ_PAGES } from './zzz-pages.js';\n",
    )
    replace_once(
        'android/app/src/main/assets/www/main.js',
        'function applyTheme() {\n',
        "const ZZZ_THEME_KEY = 'uiTheme';\n"
        "/** Local override on the phone: '' follows the agent, 'zzz' forces the ZZZ theme, 'base' forces the normal pages. */\n"
        'export function uiThemeOverride() { return store.get(ZZZ_THEME_KEY, \'\'); }\n'
        'export function isZzzTheme() {\n'
        '  if (PREVIEW) return cfg.display?.theme === \'zzz\';\n'
        '  const o = uiThemeOverride();\n'
        '  if (o === \'zzz\') return true;\n'
        '  if (o === \'base\') return false;\n'
        '  return cfg.display?.theme === \'zzz\';\n'
        '}\n'
        '/** Switches between the built-in ZZZ theme and the original pages straight from the phone. */\n'
        'export function setUiTheme(value) {\n'
        '  const v = value === \'zzz\' || value === \'base\' ? value : \'\';\n'
        '  store.set(ZZZ_THEME_KEY, v);\n'
        '  const theme = applyTheme();\n'
        '  buildLayout();\n'
        '  return theme;\n'
        '}\n'
        'function applyTheme() {\n'
        '  if (isZzzTheme()) {\n'
        '    for (const el of [document.body, document.documentElement]) {\n'
        '      el.dataset.theme = \'zzz\';\n'
        '      delete el.dataset.palette;\n'
        '    }\n'
        '    const fontStyle = cfg.display?.fontStyle || \'system\';\n'
        '    if (document.documentElement.dataset.fontStyle !== fontStyle) {\n'
        '      document.documentElement.dataset.fontStyle = fontStyle;\n'
        '      window.dispatchEvent(new Event(\'phonebox-fontstyle\'));\n'
        '    }\n'
        '    depthMotion(false);\n'
        '    return \'zzz\';\n'
        '  }\n',
        already='export function setUiTheme(',
    )
    replace_once(
        'android/app/src/main/assets/www/main.js',
        '  const enabled = (cfg.pages || []).filter((p) => p.enabled !== false && Array.isArray(p.widgets));\n'
        '  const ordered = orderPages(enabled.length ? enabled : FALLBACK_PAGES);\n',
        '  const enabled = theme === \'zzz\'\n'
        '    ? ZZZ_PAGES\n'
        '    : (cfg.pages || []).filter((p) => p.enabled !== false && Array.isArray(p.widgets));\n'
        '  const ordered = orderPages(enabled.length ? enabled : FALLBACK_PAGES);\n',
    )
    replace_once(
        'android/app/src/main/assets/www/main.js',
        '  $(\'ovGrid\').replaceChildren(...pages.slice(0, mainCount).map(tile));\n'
        '  renderRulesBtn();\n'
        '  renderAodBtn();\n'
        '  renderGraphicsBtn();\n',
        '  $(\'ovGrid\').replaceChildren(...pages.slice(0, mainCount).map(tile));\n'
        '  renderRulesBtn();\n'
        '  renderAodBtn();\n'
        '  renderGraphicsBtn();\n'
        '  $(\'ovTheme\').replaceChildren(rich(t(\'panel.themeSwitch\', { name: isZzzTheme() ? t(\'panel.themeOriginal\') : t(\'panel.themeZzz\') })));\n',
    )
    replace_once(
        'android/app/src/main/assets/www/main.js',
        "$('ovRules').addEventListener('click', (e) => { e.stopPropagation(); toggleRulesPause(); });\n",
        "$('ovTheme').addEventListener('click', (e) => { e.stopPropagation(); haptic(); closeOverview(); setUiTheme(isZzzTheme() ? 'base' : 'zzz'); });\n"
        "$('ovRules').addEventListener('click', (e) => { e.stopPropagation(); toggleRulesPause(); });\n",
    )

    # ---- index.html: overview button
    replace_once(
        'android/app/src/main/assets/www/index.html',
        '<button class="ov-pc" id="ovRules" hidden></button>',
        '<button class="ov-pc" id="ovTheme"></button><button class="ov-pc" id="ovRules" hidden></button>',
    )

    # ---- widgets/pc.js: phonebox.theme message from a Custom HTML frame
    pc_rel = 'android/app/src/main/assets/www/widgets/pc.js'
    if 'setUiTheme' not in read(pc_rel):
        text = read(pc_rel)
        if 'toggleRulesPause, fillIcon,' not in text:
            raise SystemExit('anchor not found in widgets/pc.js (import list)')
        text = text.replace('toggleRulesPause, fillIcon,', 'toggleRulesPause, setUiTheme, fillIcon,', 1)
        write(pc_rel, text)
    replace_once(
        pc_rel,
        "goto:function(p){parent.postMessage({phonebox:'goto',page:p},'*')},",
        "goto:function(p){parent.postMessage({phonebox:'goto',page:p},'*')},theme:function(v){parent.postMessage({phonebox:'theme',value:v},'*')},",
    )
    replace_once(
        pc_rel,
        "      if (m.phonebox === 'goto') gotoPageRef(m.page);\n",
        "      if (m.phonebox === 'goto') gotoPageRef(m.page);\n      if (m.phonebox === 'theme') setUiTheme(m.value);\n",
    )

    # ---- style.css: full-bleed ZZZ pages, hide standard page bar
    style_rel = 'android/app/src/main/assets/www/style.css'
    css = read(style_rel)
    if 'body[data-theme="zzz"]' not in css:
        css = css.rstrip() + """

/* Zenless Zone Zero theme: full-bleed pages with their own dock navigation */
html[data-theme="zzz"], body[data-theme="zzz"] { background: #000; }
body[data-theme="zzz"]::before { display: none; }
body[data-theme="zzz"] #pager,
body[data-theme="zzz"] .page { width: 100vw !important; height: 100vh !important; margin: 0 !important; }
body[data-theme="zzz"] .page { flex-basis: 100vw !important; padding: env(safe-area-inset-top) env(safe-area-inset-right) env(safe-area-inset-bottom) env(safe-area-inset-left) !important; }
body[data-theme="zzz"] .grid { gap: 0 !important; }
body[data-theme="zzz"] #dots,
body[data-theme="zzz"] #ptitle { display: none !important; }
body[data-theme="zzz"] .w.bare-html { border: 0 !important; border-radius: 0 !important; box-shadow: none !important; background: transparent !important; }
"""
        write(style_rel, css)

    # ---- settings.html: ZZZ option in the desktop agent's Display → Theme dropdown
    srel = 'agent/PhoneBox.Agent/settings.html'
    stext = read(srel)
    if 'value="zzz"' not in stext:
        m = re.search(r'(<select data-bind="display\.theme">.*?)(</select>)', stext, re.S)
        if not m:
            raise SystemExit('anchor not found in settings.html (display.theme select)')
        stext = stext[:m.end(1)] + '<option value="zzz" data-i18n="s.display.theme.zzz">Zenless Zone Zero</option>' + stext[m.start(2):]
        write(srel, stext)

    # ---- Config.cs: accept zzz as a stored theme
    crel = 'agent/PhoneBox.Agent/Config.cs'
    ctext = read(crel)
    if 'c.Display.Theme = ' in ctext and '"zzz"' not in ctext.split('c.Display.Theme = ', 1)[1].split('\n', 1)[0]:
        ctext = re.sub(
            r'(c\.Display\.Theme = c\.Display\.Theme is [^\n]*?)\s*\?\s*c\.Display\.Theme : "default";',
            r'\1 or "zzz" ? c.Display.Theme : "default";',
            ctext, count=1,
        )
        if '"zzz"' not in ctext.split('c.Display.Theme = ', 1)[1].split('\n', 1)[0]:
            raise SystemExit('failed to patch Config.cs theme whitelist')
        write(crel, ctext)

    # ---- i18n.js: English + Chinese labels (other locales fall back to English)
    irel = 'android/app/src/main/assets/www/i18n.js'
    itext = read(irel)
    additions = [
        ("      's.display.theme.depth': 'Depth',\n",
         "      's.display.theme.depth': 'Depth',\n      's.display.theme.zzz': 'Zenless Zone Zero',\n",
         "      's.display.theme.zzz': 'Zenless Zone Zero',\n"),
        ("      's.display.theme.depth': '景深',\n",
         "      's.display.theme.depth': '景深',\n      's.display.theme.zzz': '绝区零 · 新艾利都',\n",
         "      's.display.theme.zzz': '绝区零 · 新艾利都',\n"),
        ("      'panel.allPages': 'All pages',\n",
         "      'panel.allPages': 'All pages',\n      'panel.themeSwitch': 'Theme → {name}',\n      'panel.themeOriginal': 'Original',\n      'panel.themeZzz': 'Zenless Zone Zero',\n",
         "      'panel.themeSwitch': 'Theme → {name}',\n"),
        ("      'panel.allPages': '所有页面',\n",
         "      'panel.allPages': '所有页面',\n      'panel.themeSwitch': '主题 → {name}',\n      'panel.themeOriginal': '原版',\n      'panel.themeZzz': '绝区零版',\n",
         "      'panel.themeSwitch': '主题 → {name}',\n"),
    ]
    changed = False
    for anchor, extra, marker in additions:
        if marker in itext:
            continue
        if anchor not in itext:
            raise SystemExit(f'anchor not found in i18n.js:\n{anchor}')
        itext = itext.replace(anchor, extra, 1)
        changed = True
    if changed:
        write(irel, itext)


if __name__ == '__main__':
    main()
