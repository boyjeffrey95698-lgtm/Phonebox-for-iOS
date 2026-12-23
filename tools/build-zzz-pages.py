#!/usr/bin/env python3
"""Build the self-contained Zenless Zone Zero theme pages for PhoneBox.

Usage: python3 tools/build-zzz-pages.py --theme-src /path/to/zzz-phonebox-style --output zzz-pages.js

The source theme (https://github.com/zaughterCoding/zzz-phonebox-style, MIT) is expected at the
pinned revision used by the ios-ipa workflow. This script:
  1. adds a small "原版" (original theme) button on the ZZZ home screen;
  2. makes the music page fall back to its offline mock immediately when no PC bridge exists;
  3. downloads the OFL fonts, subsets them to Latin/punctuation and embeds them;
  4. downscales the bundled placeholder artwork and embeds assets per page;
  5. writes zzz-pages.js (ES module exporting ZZZ_PAGES) with all 4 Custom HTML pages inline.
No network is needed except the theme's own font download (skipped if the fonts are present).
"""
import argparse
import base64
import io
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image

ORDER = ['home', 'quotas', 'music', 'work']
PAGE_IDS = {'home': 'zzz-home', 'quotas': 'zzz-quotas', 'music': 'zzz-music', 'work': 'zzz-work'}
FONTS = [
    ('Russo One', 'RussoOne-Regular.ttf', '400', 'normal'),
    ('Chakra Petch', 'ChakraPetch-Regular.ttf', '400', 'normal'),
    ('Chakra Petch', 'ChakraPetch-SemiBold.ttf', '600', 'normal'),
    ('Chakra Petch', 'ChakraPetch-BoldItalic.ttf', '700', 'italic'),
    ('JetBrains Mono', 'JetBrainsMono-VF.ttf', '100 800', 'normal'),
]
FONT_UNICODES = 'U+0020-007E,U+00A0-00FF,U+2010-2027,U+2030-205E,U+2190-2193,U+25A0-25CF'
AGENT_IMAGES = [f'agents/{a}-{v}.jpeg' for a in ('claude', 'gemini', 'gpt') for v in ('hud', 'normal', 'work')]
PAGE_ASSET_PATHS = {
    'home': AGENT_IMAGES + ['agents/gemini.svg', 'home/poster-1.svg', 'home/poster-2.svg'],
    'quotas': AGENT_IMAGES,
    'music': ['music/shop-bg.svg'],
    'work': AGENT_IMAGES,
}


def patch_theme(theme_src: Path):
    home = theme_src / 'src/widgets/home-screen.html'
    s = home.read_text(encoding='utf-8')
    if 'id="themeBtn"' not in s:
        anchor = '  .res { display: flex; gap: .8vw; cursor: pointer; flex: none; }'
        if anchor not in s:
            raise SystemExit('build-zzz-pages: home-screen.html .res anchor moved')
        s = s.replace(anchor, anchor + '\n  #themeBtn { flex: none; height: 4.8vh; min-height: 26px; padding: 0 1.3vh; font-size: 2.1vh; cursor: pointer; }\n  #themeBtn:active { filter: brightness(1.15); }', 1)
        anchor2 = '    <div class="res" id="res"></div>\n  </header>'
        if anchor2 not in s:
            raise SystemExit('build-zzz-pages: home-screen.html header anchor moved')
        s = s.replace(anchor2, '    <div class="res" id="res"></div>\n    <button class="zzz-pill" id="themeBtn" aria-label="切换回原版主题"><span>原版</span></button>\n  </header>', 1)
        anchor3 = "  $('menu').onclick = function () { ZZZ.goto(ZZZ.page('work')); };"
        if anchor3 not in s:
            raise SystemExit('build-zzz-pages: home-screen.html menu handler anchor moved')
        s = s.replace(anchor3, anchor3 + "\n  var themeBtn = $('themeBtn');\n  if (window.phonebox && window.phonebox.theme) themeBtn.onclick = function () { window.phonebox.theme('base'); };\n  else themeBtn.classList.add('zzz-hide');", 1)
        home.write_text(s, encoding='utf-8')

    music = theme_src / 'src/widgets/music-deck.html'
    s = music.read_text(encoding='utf-8')
    if 'if (!bridge) { if (!S) LocalSrc.state().then(apply); return; }' not in s:
        anchor = '  function connect(tries) {\n    fresh(BridgeSrc.state()).then(function (s) {'
        if anchor not in s:
            raise SystemExit('build-zzz-pages: music-deck.html connect anchor moved')
        s = s.replace(anchor, '  function connect(tries) {\n    if (!bridge) { if (!S) LocalSrc.state().then(apply); return; }\n    fresh(BridgeSrc.state()).then(function (s) {', 1)
        music.write_text(s, encoding='utf-8')


def css_min(css: str) -> str:
    css = re.sub(r'/\*.*?\*/', '', css, flags=re.S)
    return '\n'.join(line.strip() for line in css.splitlines() if line.strip())


def b64(data: bytes, mime: str) -> str:
    return f'data:{mime};base64,' + base64.b64encode(data).decode('ascii')


def optimized_image(src: Path) -> bytes:
    im = Image.open(src).convert('RGB')
    w, h = im.size
    m = max(w, h)
    limit = 720 if 'hud' in src.name else 480 if 'square' in src.name else 560
    if m > limit:
        k = limit / m
        im = im.resize((max(1, round(w * k)), max(1, round(h * k))), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, 'JPEG', quality=80, optimize=True, progressive=True)
    return buf.getvalue()


def ensure_fonts(theme_src: Path):
    fonts = theme_src / 'assets' / 'fonts'
    needed = [f[1] for f in FONTS]
    if all((fonts / n).exists() for n in needed):
        return fonts
    script = theme_src / 'scripts' / 'fetch-fonts.py'
    if not script.exists():
        raise SystemExit('build-zzz-pages: fonts missing and scripts/fetch-fonts.py not found')
    subprocess.run([sys.executable, str(script)], cwd=theme_src, check=True)
    if not all((fonts / n).exists() for n in needed):
        raise SystemExit('build-zzz-pages: font download did not produce all expected fonts')
    return fonts


def subset_fonts(fonts: Path, out_dir: Path):
    from fontTools.subset import main as subset_main
    out_dir.mkdir(parents=True, exist_ok=True)
    for _, name, _, _ in FONTS:
        src = fonts / name
        dst = out_dir / name
        subset_main([str(src), f'--unicodes={FONT_UNICODES}', '--layout-features=*', f'--output-file={dst}'])
        if not dst.exists():
            raise SystemExit(f'build-zzz-pages: font subset failed for {name}')


def build_inline_assets(theme_src: Path, paths):
    out = {}
    for rel in paths:
        src = theme_src / 'assets' / rel
        if not src.is_file():
            raise SystemExit(f'build-zzz-pages: missing asset {rel}')
        if src.suffix.lower() in ('.jpg', '.jpeg'):
            out[rel] = b64(optimized_image(src), 'image/jpeg')
        elif src.suffix.lower() == '.svg':
            out[rel] = b64(src.read_bytes(), 'image/svg+xml')
        else:
            raise SystemExit(f'build-zzz-pages: unsupported asset {rel}')
    return out


def font_css(subset_dir: Path) -> str:
    rules = []
    for fam, file, weight, style in FONTS:
        data = (subset_dir / file).read_bytes()
        rules.append(f"@font-face{{font-family:'{fam}';src:url('{b64(data, 'font/ttf')}');font-weight:{weight};font-style:{style};font-display:block}}")
    return '\n'.join(rules)


def build_widget(theme_src: Path, name: str, head_html: str) -> str:
    html = (theme_src / 'src' / 'widgets' / name).read_text(encoding='utf-8')
    if '<!--ZZZ:HEAD-->' not in html:
        raise SystemExit(f'build-zzz-pages: {name} missing head marker')
    html = re.sub(r'<style>(.*?)</style>', lambda m: '<style>\n' + css_min(m.group(1)) + '\n</style>', html, flags=re.S)
    return html.replace('<!--ZZZ:HEAD-->', head_html, 1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--theme-src', required=True, type=Path)
    ap.add_argument('--output', required=True, type=Path)
    args = ap.parse_args()
    theme_src = args.theme_src.resolve()
    if not (theme_src / 'src' / 'shared' / 'zzz-core.js').exists():
        raise SystemExit(f'build-zzz-pages: not a zzz-phonebox-style checkout: {theme_src}')
    patch_theme(theme_src)
    fonts_dir = ensure_fonts(theme_src)
    cfg = json.loads((theme_src / 'theme.config.example.json').read_text(encoding='utf-8'))
    cfg['bridge'] = ''
    runtime_cfg = {k: v for k, v in cfg.items() if k != 'inlineAssets'}

    with tempfile.TemporaryDirectory() as td:
        subset_dir = Path(td)
        subset_fonts(fonts_dir, subset_dir)
        css_shared = '\n'.join([
            font_css(subset_dir),
            css_min((theme_src / 'src/shared/tokens.css').read_text(encoding='utf-8')),
            css_min((theme_src / 'src/shared/base.css').read_text(encoding='utf-8')),
        ])
        core = (theme_src / 'src/shared/zzz-core.js').read_text(encoding='utf-8')

        def head_for(key):
            inline = build_inline_assets(theme_src, PAGE_ASSET_PATHS[key])
            cfg_js = json.dumps({**runtime_cfg, 'inlineAssets': inline}, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
            return f'<style>\n{css_shared}\n</style>\n<script>window.ZZZ_CONFIG={cfg_js};</script>\n<script>\n{core}\n</script>\n'

        pages = []
        for key in ORDER:
            lay = json.loads((theme_src / 'src/pages' / f'{key}.layout.json').read_text(encoding='utf-8'))
            page = {
                'id': PAGE_IDS[key],
                'title': (cfg.get('pages') or {}).get(key, key),
                'icon': lay.get('icon', ''),
                'enabled': True,
                'appearance': lay.get('appearance', {'gap': 0, 'pagePadding': 0}),
                'widgets': [],
            }
            if 'idleSec' in lay:
                page['idleSec'] = lay['idleSec']
            head_html = head_for(key)
            for w in lay['widgets']:
                out = {'type': w['type'], 'x': w['x'], 'y': w['y'], 'w': w['w'], 'h': w['h'], 'options': dict(w.get('options') or {})}
                if w.get('appearance'):
                    out['appearance'] = w['appearance']
                if w['type'] == 'html':
                    out['options'] = {'html': build_widget(theme_src, w['src'], head_html), 'url': '', **out['options']}
                page['widgets'].append(out)
            pages.append(page)

    out = args.output
    out.parent.mkdir(parents=True, exist_ok=True)
    js = ('// Generated from zaughterCoding/zzz-phonebox-style (MIT) for PhoneBox for iOS.\n'
          '// Bundled self-contained: all artwork, fonts and scripts are inlined; no local bridge server is required.\n'
          'export const ZZZ_PAGES = ' + json.dumps(pages, ensure_ascii=False, separators=(',', ':')) + ';\n')
    out.write_text(js, encoding='utf-8')
    print(f'built {out} ({out.stat().st_size / 1024:.0f} KB, {len(pages)} pages)')


if __name__ == '__main__':
    main()
