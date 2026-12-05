import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

def test_arabic_locale_is_rtl_and_complete():
    data = json.loads((ROOT / 'desktop/localization/ar-SA.json').read_text(encoding='utf-8'))
    assert data['language'] == 'ar'
    assert data['direction'] == 'rtl'
    required = {'applications','files','settings','network','security','system','terminal','search','shutdown','restart','language','desktop','accessibility'}
    assert required <= set(data['strings'])

def test_desktop_profiles_cover_required_families():
    data = json.loads((ROOT / 'desktop/desktop_profiles.json').read_text(encoding='utf-8'))
    for family in ('linux','windows','macos','chimera'):
        assert data['profiles'][family]
    assert any(p['id'] == 'chimera-arabic' and p['direction'] == 'rtl' for p in data['profiles']['chimera'])

def test_upstream_catalog_is_metadata_only():
    data = json.loads((ROOT / 'desktop/upstream_desktop_catalog.json').read_text(encoding='utf-8'))
    assert data['policy'].startswith('Compatibility metadata only')
    assert {x['family'] for x in data['desktops']} >= {'linux','windows','macos'}


def test_waybar_exposes_working_sway_layout_switcher():
    data = json.loads((ROOT / 'desktop/aurora/waybar/config.jsonc').read_text(encoding='utf-8'))
    assert 'sway/language' in data['modules-right']
    module = data['sway/language']
    assert module['format'] == '{short}'
    assert 'xkb_switch_layout next' in module['on-click']
    assert 'English (US)' in module['on-click-right']
    assert 'Arabic' in module['on-click-right']


def test_arabic_and_latin_font_pack_is_pinned_and_licensed():
    data = json.loads((ROOT / 'config/fonts/free-fonts.json').read_text(encoding='utf-8'))
    assert data['source_revision']['immutable'] is True
    assert len(data['source_revision']['commit']) == 40
    families = {font['family'] for font in data['fonts'] if font.get('included_in_build')}
    assert {'Noto Sans Arabic', 'Noto Naskh Arabic', 'Amiri', 'Scheherazade New', 'Noto Sans'} <= families
    assert all(font['license'] == 'SIL Open Font License 1.1' for font in data['fonts'] if font.get('included_in_build'))


def test_iso_builder_stages_pinned_arabic_and_english_font_binaries():
    script = (ROOT / 'build-chimera-iso.sh').read_text(encoding='utf-8')
    assert 'tools/build-arabic-font-pack.sh' in script
    assert '/usr/local/share/fonts/chimera-ar-en' in script
    assert 'ISO_DIR/system/fonts/ar-en' in script
    assert 'font-manifest.tsv' in script or 'font_stage/.' in script
