"""Las marcas y los programas de siempre, en piezas de vidrio como las de Ágora: sin placa y sin logo pegado.

Cada dibujo va en 48 × 48 y sale por `vitral_ciudad.svg`, que pone el plomo claro entre las piezas.
"""
T, S, K, B, A, G, M, R, V, J, N, C, W = '#ff8f6b', '#f5b21d', '#8cc8ff', '#5a8df0', '#25c0c8', '#1fbf83', '#8fe9c4', '#ee4f9b', '#9b6be0', '#ee4438', '#23414e', '#cfd9da', '#ffffff'


def f(d, c, more=''):
    return f'<path d="{d}" fill="{c}" {more}/>'


def line(d, c, w=3):
    """Un trazo de color, sin el plomo blanco."""
    return f'<path d="{d}" fill="none" stroke="{c}" stroke-opacity="1" stroke-width="{w}" stroke-linecap="round" stroke-linejoin="round"/>'


def spin(d, colors, n):
    return ''.join(f(d, colors[k % len(colors)], f'transform="rotate({360 / n * k:.1f} 24 24)"') for k in range(n))


def disc(a, b, c):
    """Un disco en tres cristales."""
    return f'<circle cx="24" cy="24" r="20" fill="{a}"/>' + f('M24 24V4a20 20 0 0 1 17.300 10z', b) + f('M24 24l17.300 10A20 20 0 0 1 12 40z', c)


def tile(a, b, c):
    """Un azulejo en tres cristales, para las marcas que son cuadradas."""
    return f'<rect x="5" y="5" width="38" height="38" rx="10" fill="{a}"/>' + f('M15 5h18a10 10 0 0 1 10 10v5z', b) + f('M5 28l24 15H15A10 10 0 0 1 5 33z', c)


def screen(a, b, inside=''):
    return f'<rect x="4" y="7" width="40" height="28" rx="6" fill="{a}"/>' + f('M10 7h28a6 6 0 0 1 6 6v10L16 7z', b) + inside + f('M19 35h10l3 7H16z', C)


def phone(a, b, inside=''):
    return f'<rect x="12" y="3" width="24" height="42" rx="7" fill="{a}"/>' + f('M12 32 36 12V10a7 7 0 0 0-7-7H19a7 7 0 0 0-7 7z', b) + inside


def page(a, b, inside=''):
    """Una hoja con la esquina doblada."""
    return f('M13 4h16l11 11v24a5 5 0 0 1-5 5H13a5 5 0 0 1-5-5V9a5 5 0 0 1 5-5z', a) + f('M8 30 40 18v21a5 5 0 0 1-5 5H13a5 5 0 0 1-5-5z', b, 'fill-opacity=".55"') + f('M29 4l11 11H32a3 3 0 0 1-3-3z', W) + inside


def term(c, d=S):
    return f'<rect x="4" y="7" width="40" height="34" rx="9" fill="{N}"/>' + f('M13 7h22L4 28V16a9 9 0 0 1 9-9z', c, 'fill-opacity=".28"') + f('M12 16 24 24 12 32z', c) + f'<rect x="25" y="29" width="12" height="5" rx="2" fill="{d}"/>'


def gear(a, b, core):
    return spin('M19.500 4h9l1.500 9H18z', (a, b), 8) + f'<circle cx="24" cy="24" r="14" fill="{a}"/>' + f('M24 10a14 14 0 0 1 14 14H24z', b) + f'<circle cx="24" cy="24" r="6" fill="{core}"/>'


def drive(a, b, light, inside=''):
    return f('M11 10h26l6 18H5z', a) + f('M24 10h13l6 18z', b) + f'<rect x="5" y="28" width="38" height="12" rx="4" fill="{b}"/><circle cx="36" cy="34" r="2.600" fill="{light}"/>' + inside


def play(c, x=0):
    return f(f'M{19 + x} 15v18l15-9z', c)


def sheet(c):
    """El interior de una hoja de LibreOffice."""
    return {'writer': f('M14 20h18v3H14zM14 27h20v3H14zM14 34h13v3H14z', W), 'calc': ''.join(f'<rect x="{14 + 7.300 * (k % 3):.1f}" y="{19 + 7 * (k // 3)}" width="6" height="5.500" rx="1" fill="{S if k == 4 else W}"/>' for k in range(9)),
            'impress': f('M14 20h20v13H14z', W) + f('M21 23v7l6-3.500z', J) + f('M22.500 33h3v6h-3z', W), 'draw': f'<circle cx="19" cy="25" r="5.500" fill="{W}"/>' + f('M22 38l7-13 7 13z', J), 'math': line('M13 29h3.500l3.500 7 4.500-16h10', W, 2.800) + line('M27 27l6 8m0-8-6 8', W, 2.600),
            'base': f('M14 22c0-4 20-4 20 0v13c0 4-20 4-20 0z', W) + f'<ellipse cx="24" cy="22" rx="10" ry="3.200" fill="{S}"/>', 'start': f('M14 22h8v8h-8z', B) + f('M25 22h8v8h-8z', G) + f('M14 33h8v6h-8z', S) + f('M25 33h8v6h-8z', J)}[c]


HANDSET = 'M16.800 13.200c1-1 2.600-.8 3.200.4l1.800 3.500c.4.900.2 1.800-.4 2.500l-1.400 1.400c1.200 2.600 3.200 4.600 5.800 5.800l1.400-1.400c.7-.6 1.600-.8 2.500-.4l3.500 1.800c1.200.6 1.400 2.200.4 3.200-1.700 1.700-4 2.500-6.300 1.800-5.700-1.600-10.600-6.500-12.300-12.300-.7-2.300.1-4.600 1.800-6.300z'
BUBBLE = 'M24 4a19.500 19.500 0 1 1-9.300 36.600L4 44l3.400-10.600A19.500 19.500 0 0 1 24 4z'
ICONS = {
    'm_whatsapp': f(BUBBLE, '#22c15e') + f('M24 4a19.500 19.500 0 0 1 16.900 9.800L24 23.500z', '#9df5bd') + f('M43.500 23.500A19.500 19.500 0 0 1 24 43V23.500z', '#0d9a53') + f('M7.400 33.400 4 44l10.700-3.400L24 23.500z', '#5fdc8c') + f(HANDSET, W, 'fill-opacity="1"'),
    'm_chatgpt': spin('M24 23C14.500 18 15.500 7 24 3.500 32.500 7 33.500 18 24 23z', ('#2fd3a0', '#0f9e78', '#9ff2d4'), 6) + f('M24 17l6 3.500v7L24 31l-6-3.500v-7z', W),
    'm_claude': spin('M24 24 20.800 5.500a3.300 3.300 0 0 1 6.400 0z', ('#ff8a63', '#e0552f', '#ffb596'), 12) + f'<circle cx="24" cy="24" r="4.500" fill="{W}"/>',
    'm_gemini': f('M24 3c2 13 8 19 21 21-13 2-19 8-21 21C22 32 16 26 3 24 16 22 22 16 24 3z', B) + f('M24 3c2 13 8 19 21 21H24z', K) + f('M24 45C22 32 16 26 3 24h21z', V),
    'm_chrome': f('M24 24 6.700 14A20 20 0 0 1 41.300 14z', J) + f('M24 24 41.300 14A20 20 0 0 1 24 44z', '#ffc928') + f('M24 24v20A20 20 0 0 1 6.700 14z', '#22b35e') + f('M24 4a20 20 0 0 1 17.300 10H24z', '#ff8478') + f('M24 44 33 28l8.300-14A20 20 0 0 1 24 44z', S) + f'<circle cx="24" cy="24" r="10" fill="{W}"/><circle cx="24" cy="24" r="7.300" fill="#3f82f2"/>' + f('M24 16.700a7.300 7.300 0 0 1 7.300 7.300H24z', K),
    'm_firefox': f'<circle cx="24" cy="25" r="19" fill="{V}"/>' + f('M24 25a10 10 0 0 0 19-1c1 12-8 20-19 20S4 36 5 24c.4-6 4-11 7-14 0 3 2 5 4 6 1-6 5-10 9-12 0 5 3 8 7 9-8-1-13 6-8 12z', '#ff7a2f') + f('M32 13c6 1 11 6 11 11a10 10 0 0 1-19 1c6 3 11-5 8-12z', S) + f('M5 24c0 10 7 17 19 20-10-5-14-12-13-22z', '#ee4f6b'),
    'm_tor': f'<circle cx="24" cy="24" r="20" fill="#7d4fc4"/>' + f('M24 4a20 20 0 0 1 0 40z', '#c9a6ff') + f('M24 11a13 13 0 0 1 0 26z', V) + f('M24 18a6 6 0 0 1 0 12z', W),
    'm_discord': f('M11 10c8-3.500 18-3.500 26 0 5 8 7 16 6 25-3 3-7 4-10 4.500l-2.500-4h-13l-2.500 4C12 39 8 38 5 35 4 26 6 18 11 10z', '#6a78f5') + f('M24 7.500c4.500 0 9 .8 13 2.500 5 8 7 16 6 25L24 24z', '#9aa6ff') + f'<ellipse cx="17.500" cy="25" rx="4" ry="4.600" fill="{W}"/><ellipse cx="30.500" cy="25" rx="4" ry="4.600" fill="{W}"/>',
    'm_steam': disc('#1f5fa8', '#7cc4f0', '#123a6b') + line('M12 27l9 5 10-13', W, 4) + f'<circle cx="31" cy="18" r="7" fill="{W}"/><circle cx="31" cy="18" r="3.600" fill="{B}"/><circle cx="19" cy="31" r="4.600" fill="{K}"/>',
    'm_spotify': disc('#1fbf5f', '#8ff0b4', '#0f9a55') + line('M13 18.500c8-2.500 16-1.500 23 2.200M14.500 25c7-2 13-1 18.500 2M16 31.300c5-1.400 10-.7 14 1.500', W, 3.200),
    'm_youtube': f('M10 9h28a7 7 0 0 1 7 7v16a7 7 0 0 1-7 7H10a7 7 0 0 1-7-7V16a7 7 0 0 1 7-7z', '#f0383c') + f('M10 9h28a7 7 0 0 1 7 7v4L3 14.500A7 7 0 0 1 10 9z', '#ff8a7d') + f('M3 30l24 9H10a7 7 0 0 1-7-7z', '#b81f36') + play(W),
    'm_netflix': f('M10 4h9v40h-9z', '#b81f2d') + f('M29 4h9v40h-9z', '#b81f2d') + f('M10 4h9l19 40h-9z', '#ff4a50'),
    'm_prime': screen('#1c74c9', K, play(W, -2).replace('15v18', '12v16').replace('15-9z', '14-8z')),
    'm_twitch': f('M9 4h32v24L30 39h-8l-6 6v-6H7V11z', V) + f('M9 4h32v10L7 26V11z', '#c9a6ff') + f('M20 13h4.500v11H20zM30 13h4.500v11H30z', W),
    'm_instagram': f'<rect x="4" y="4" width="40" height="40" rx="12" fill="{R}"/>' + f('M16 4h16a12 12 0 0 1 12 12v8L24 24z', V) + f('M4 24l20 0-6 20h-2A12 12 0 0 1 4 32z', S) + f'<circle cx="24" cy="24" r="10" fill="{W}"/><circle cx="24" cy="24" r="6.500" fill="{T}"/><circle cx="35" cy="13" r="2.600" fill="{W}"/>',
    'm_facebook': disc('#3f74e8', K, '#2450b8') + f('M26 44V28h6l1-6.500h-7V18c0-2 1-3.300 3.500-3.300H33V9.200C32 9 30.500 9 29 9c-6 0-9.500 3.300-9.500 9v3.500H14V28h5.500v15.500z', W),
    'm_x': f('M5 5h12l26 38H31z', N) + f('M5 5h12l9 13z', K) + f('M40 5h4L28 22l-2-3zM22 26l2 4L10 43H5z', C),
    'm_reddit': f'<circle cx="10" cy="24" r="5" fill="{T}"/><circle cx="38" cy="24" r="5" fill="{T}"/><ellipse cx="24" cy="28" rx="17" ry="13" fill="#ff6a3d"/>' + f('M24 15c9.400 0 17 5.800 17 13H24z', '#ffb08f') + line('M24 15l2-9 8 2', '#ff6a3d', 2.600) + f'<circle cx="35" cy="8" r="3.400" fill="{T}"/><circle cx="17.500" cy="26" r="3" fill="{W}"/><circle cx="30.500" cy="26" r="3" fill="{W}"/>' + line('M17 33c4 3 10 3 14 0', W, 2.400),
    'm_linkedin': tile('#2a78c8', K, '#1a559a') + f('M12 20h6v16h-6z', W) + f'<circle cx="15" cy="14.500" r="3.300" fill="{W}"/>' + f('M21 20h6v2.400c3-4.400 10-3 10 4V36h-6v-8c0-4-4-4-4 0v8h-6z', W),
    'm_tiktok': f('M22 4h7c.5 5 4 8.500 9 9v7c-3.500 0-6.500-1-9-3v14A12.500 12.500 0 1 1 17 18.600v7.600A5.300 5.300 0 1 0 22 31z', A) + f('M25 4h4c.5 5 4 8.500 9 9v7c-3.500 0-6.500-1-9-3v14c0 7-6 12.500-12 12.500 5-2 8-6 8-12z', R),
    'm_github': disc('#5b6fd8', '#b9c4ff', '#3a489c') + f('M14 11l5 3.500a17 17 0 0 1 10 0L34 11c1.500 3 1.500 5.500.8 7.500 5 7 1.200 14.500-5.800 15.500 1.500 2 1.200 5 1.200 9.500H18.500v-5c-4 1-6-1-7-4 2.500 0 3 2 7 1.500 0-1 .3-1.600.8-2-7-1-10.800-8.500-5.800-15.500-.8-2-.8-4.500.5-7.500z', W),
    'm_amazon': tile('#ffb03a', '#ffe0a3', '#ef8a1d') + line('M12 28c7 6 17 6 24 0M36 34l1-7-6 1', '#143645', 3.200) + f('M17 12h14v10H17z', W) + f('M17 12h14l-7 6z', '#ffd38a'),
    'm_notion': f('M8 9 33 5l8 6v28l-26 4-7-8z', C) + f('M8 9 33 5l8 6-26 3z', W) + f('M15 14l26-3v28l-26 4z', '#eef5f2') + line('M22 34V20l12 13V19', '#143645', 3.200),
    'm_drive': f('M17 6h14l14 24H31z', S) + f('M17 6l7 12L10 42 3 30z', G) + f('M18 30h27l-7 12H10z', B),
    'm_maps': f('M24 3a15 15 0 0 1 15 15c0 10-9 15-15 27C18 33 9 28 9 18A15 15 0 0 1 24 3z', '#1fbf83') + f('M24 3a15 15 0 0 1 15 15H24z', B) + f('M9 18h15L14 31c-3-4-5-8-5-13z', S) + f('M24 3v15H9A15 15 0 0 1 24 3z', J) + f'<circle cx="24" cy="18" r="6" fill="{W}"/>',
    'm_vlc': f('M20 4h8l3 10H17z', '#ff9a3d') + f('M17 14h14l2.500 8h-19z', W) + f('M14.500 22h19l3 10h-25z', '#ff7a1f') + f('M6 32h36l3 9a3 3 0 0 1-3 3H6a3 3 0 0 1-3-3z', S) + f('M6 32h36l-39 9z', '#ffd38a'),
    'm_mpv': disc('#8f3f9b', '#e6a6ee', '#5f2468') + f'<circle cx="24" cy="24" r="12" fill="{W}"/>' + f('M20.500 17.500v13L31 24z', '#8f3f9b'),
    'm_play': screen(B, K, play(W, -2).replace('15v18', '12v16').replace('15-9z', '14-8z')),
    'm_obs': disc('#3c5560', C, '#23414e') + spin('M24 22c-1-7 3-12 9-12-3 3-3 7-2 10-2 2-4 3-7 2z', (W, K, C), 3) + f'<circle cx="24" cy="24" r="3.500" fill="{N}"/>',
    'm_blender': f('M3 30 25 12l3 3-6 5h20l-4 5z', '#ffb03a') + f'<circle cx="29" cy="28" r="15" fill="#ff8038"/>' + f('M29 13a15 15 0 0 1 15 15H29z', S) + f'<circle cx="29" cy="28" r="9" fill="{W}"/><circle cx="29" cy="28" r="5.500" fill="#2a78c8"/>',
    'm_gimp': f('M6 10l9 6c5-3 13-3 18 0l9-6c1 8 1 14-2 19-3 6-9 10-16 10S11 35 8 29C5 24 5 18 6 10z', '#a08a72') + f('M24 14c4 0 7 .8 9 2l9-6c1 8 1 14-2 19L24 25z', '#cbb79f') + f'<circle cx="17" cy="23" r="4.500" fill="{W}"/><circle cx="31" cy="23" r="4.500" fill="{W}"/><circle cx="18" cy="23" r="2" fill="{N}"/><circle cx="30" cy="23" r="2" fill="{N}"/>' + f('M19 32c4 2 8 2 11-1l13 9-3 4z', T),
    'm_krita': f'<circle cx="22" cy="26" r="18" fill="{R}"/>' + f('M22 26V8a18 18 0 0 1 17 12z', S) + f('M22 26l17-6a18 18 0 0 1-8 21.500z', A) + f('M22 26l9 15.500A18 18 0 0 1 7 36z', V) + f('M43 3 21 24l-5 9 9-5L45 6z', W),
    'm_kdenlive': f'<rect x="4" y="10" width="40" height="28" rx="5" fill="#3c5560"/>' + f('M4 15a5 5 0 0 1 5-5h12v28H9a5 5 0 0 1-5-5z', K) + f('M27 10h12a5 5 0 0 1 5 5v18a5 5 0 0 1-5 5H27z', B) + f('M19 5h10l-3 6v26l3 6H19l3-6V11z', J),
    'm_code': f('M33 4l11 5v30l-11 5L15 27l-8 6-4-3 7-6-7-6 4-3 8 6z', '#2a9be0') + f('M33 4l11 5v30l-11 5z', K) + f('M33 14v20L20 24z', W),
    'm_vscodium': disc('#3f74e8', K, '#2450b8') + line('M12 20c4-7 9-7 12-1s8 8 13-2M12 31c5 5 10 3 12-4', W, 3.200),
    'm_antigravity': f('M24 5c8 0 11 14 20 34-8 0-12-10-20-10S12 39 4 39C13 19 16 5 24 5z', B) + f('M24 5c8 0 11 14 20 34-8 0-12-10-20-10z', T) + f('M24 5c4 0 6.500 3.500 9 9L24 20z', S) + f('M15 14c2.500-5.500 5-9 9-9v15z', G),
    'm_obsidian': f('M26 3 39 15l3 14-9 16-17-4L7 29l6-17z', V) + f('M26 3 39 15l-12 9z', '#c9a6ff') + f('M39 15l3 14-9 16-6-21z', '#7d4fc4') + f('M13 12 26 3l1 21-14 5z', '#b78af0') + f('M7 29l6-17v17l3 12z', '#5f3aa8'),
    'm_filezilla': tile('#c8323a', '#ff8a7d', '#8f1f2d') + f('M12 13h15l-1 5h-9l-1 4h8l-1 5h-8l-2 9H8z', W) + f('M26 22h14l-1 4-8 6h7l-1 4H23l1-4 8-6h-7z', W),
    'm_wireshark': f('M4 40C6 24 18 9 36 5c-4 8-2 14 1 20 2 5 4 10 7 15z', '#2a78c8') + f('M36 5c-4 8-2 14 1 20L16 40H4C6 24 18 9 36 5z', K) + f('M4 40c10-8 26-8 40 0z', '#8fe9e4'),
    'm_torrent': disc(B, K, '#2450b8') + f('M20 11h8v13h7L24 36 13 24h7z', W),
    'm_onion': f('M24 3c2 7 17 10 17 25 0 10-8 16-17 16S7 38 7 28C7 13 22 10 24 3z', V) + f('M24 3c2 7 17 10 17 25 0 10-8 16-17 16z', '#c9a6ff') + f('M24 14c1 5 9 8 9 16s-4 9-9 14c-5-5-9-6-9-14s8-11 9-16z', R),
    'm_remote': screen('#2fb8a0', M, f('M13 17l7 5-7 5zM35 15l-7 5 7 5z', W)),
    'm_calibre': f('M6 8h10v34H6z', '#a0522d') + f('M6 8h10v10H6z', S) + f('M18 5h10v37H18z', G) + f('M18 5h10v9H18z', M) + f('M29 10l9-2 6 32-9 2z', B) + f('M29 10l9-2 2 9-9 2z', K),
    'm_book': f('M5 9c8-3 14-2 19 2v32c-5-4-11-5-19-2z', S) + f('M43 9c-8-3-14-2-19 2v32c5-4 11-5 19-2z', T) + f('M24 11v32c5-4 11-5 19-2V28z', '#ee6f5b') + f('M10 16l9 1v3l-9-1zM10 23l9 1v3l-9-1zM29 17l9-1v3l-9 1z', W),
    'm_drive_disk': drive(C, '#9fb4bd', G), 'm_partition': drive(M, G, S, f('M19 12h10l3 14H16z', W)), 'm_tree': drive('#ffb08f', T, W, line('M24 25v-9m0 4-6-4m6 1 6-3', W, 2.600)),
    'm_gauge': f('M4 34a20 20 0 0 1 40 0z', A) + f('M24 14a20 20 0 0 1 20 20H24z', K) + f('M22 31 36 18l-9 16z', J) + f'<circle cx="24" cy="33" r="4" fill="{W}"/>',
    'm_pulse': screen(N, G, line('M8 23h8l3-8 5 14 4-9 2 3h9', M, 2.800)),
    'm_bars': f'<rect x="4" y="5" width="40" height="38" rx="9" fill="{N}"/>' + f('M10 26h6v11h-6z', G) + f('M19 17h6v20h-6z', S) + f('M28 11h6v26h-6z', J) + f('M37 22h3v15h-3z', A),
    'm_chip': f('M14 2h4v44h-4zM22 2h4v44h-4zM30 2h4v44h-4zM2 14h44v4H2zM2 22h44v4H2zM2 30h44v4H2z', C) + f'<rect x="8" y="8" width="32" height="32" rx="6" fill="{G}"/>' + f('M14 8h20a6 6 0 0 1 6 6v8L8 14a6 6 0 0 1 6-6z', M) + f('M17 17h14v14H17z', S),
    'm_gpu': f'<rect x="3" y="12" width="42" height="24" rx="5" fill="#c8323a"/>' + f('M8 12h32a5 5 0 0 1 5 5v5L3 14.500A5 5 0 0 1 8 12z', '#ff8a7d') + f'<circle cx="15" cy="24" r="8" fill="{N}"/><circle cx="33" cy="24" r="8" fill="{N}"/>' + ''.join(f(f'M{x} 24v-7a7 7 0 0 1 6 3.500zM{x} 24l6 3.500a7 7 0 0 1-6 3.500zM{x} 24l-6-3.500a7 7 0 0 0 0 7z', C) for x in (15, 33)) + f('M9 36h20v5H9z', S),
    'm_fan': disc('#3c5560', K, N) + spin('M24 24c-6-5-5-14 1-17 5 3 6 11-1 17z', (A, V, R, K), 4) + f'<circle cx="24" cy="24" r="4" fill="{W}"/>',
    'm_rgb': f'<circle cx="24" cy="24" r="20" fill="{V}"/>' + ''.join(f('M24 24V4a20 20 0 0 1 17.300 10z', c, f'transform="rotate({60 * k} 24 24)"') for k, c in enumerate((J, S, G, A, B, R))) + f('M24 13a8 8 0 0 1 5 14v5H19v-5a8 8 0 0 1 5-14z', W),
    'm_rog': f('M3 28C14 16 28 10 45 9 36 14 30 20 26 27c8-2 13-6 17-11-2 12-10 20-22 20-6 0-9-3-10-7z', '#e03a45') + f('M3 28C14 16 28 10 45 9 36 14 30 20 26 27l-15 2z', '#ff8a7d') + f('M8 33l5-1c1 4 5 6 9 6-6 3-12 1-14-5z', C),
    'm_store': f('M7 15h34l3 25a4 4 0 0 1-4 4H8a4 4 0 0 1-4-4z', B) + f('M7 15h34l1 10L5 34z', K) + line('M16 20v-7a8 8 0 0 1 16 0v7', W, 3.200) + f('M24 25l3 5 5 .8-3.800 4 .8 5.200-5-2.500-5 2.500.8-5.200-3.800-4 5-.8z', S),
    'm_gear': gear(A, K, W), 'm_gear_warm': gear(T, S, W), 'm_gear_violet': gear(V, '#c9a6ff', S), 'm_gear_blue': gear(B, K, S),
    'm_sliders': f'<rect x="4" y="5" width="40" height="38" rx="10" fill="{V}"/>' + f('M14 5h20a10 10 0 0 1 10 10v4L4 22v-7A10 10 0 0 1 14 5z', '#c9a6ff') + f('M10 15h28v3.500H10zM10 29h28v3.500H10z', W) + f'<circle cx="30" cy="16.700" r="5" fill="{S}"/><circle cx="18" cy="30.700" r="5" fill="{T}"/>',
    'm_globe': f'<circle cx="24" cy="24" r="20" fill="{B}"/>' + f('M24 4a20 20 0 0 1 20 20H24z', K) + f('M10 12c7-3 10 0 9 5s-6 4-7 9-5 2-8-1c0-5 2-10 6-13zM27 25c6-2 12 0 14 4-3 7-7 11-11 13-3-4 0-7-3-10s-2-6 0-7z', G),
    'm_net': f('M22 14h4v10h12v8h-4v-4H14v4h-4v-8h12z', C) + f'<rect x="15" y="4" width="18" height="13" rx="4" fill="{B}"/><rect x="3" y="30" width="17" height="13" rx="4" fill="{A}"/><rect x="28" y="30" width="17" height="13" rx="4" fill="{G}"/>' + f('M19 4h10a4 4 0 0 1 4 4v2L15 13V8a4 4 0 0 1 4-4z', K),
    'm_printer': f('M13 4h22v14H13z', W) + f('M9 16h30a5 5 0 0 1 5 5v14H4V21a5 5 0 0 1 5-5z', B) + f('M9 16h30a5 5 0 0 1 5 5v3L4 27v-6a5 5 0 0 1 5-5z', K) + f('M12 29h24v15H12z', W) + f('M15 34h18v3H15z', R) + f('M15 39h12v2.500H15z', S),
    'm_scanner': f('M6 26 32 5l4 4L14 28z', M) + f'<rect x="4" y="27" width="40" height="15" rx="5" fill="#2fb8a0"/>' + f('M9 31h24v3.500H9z', '#e9fff6') + f'<circle cx="38" cy="35" r="2.600" fill="{S}"/>',
    'm_phone': phone(B, K, f('M24 17l9 7-9 7v-4h-8v-6h8z', W)), 'm_android': phone('#1fa968', M, f('M15 27a9 9 0 0 1 18 0z', W) + f('M15 29h18v6H15z', W) + f'<circle cx="21" cy="23.500" r="1.300" fill="{N}"/><circle cx="27" cy="23.500" r="1.300" fill="{N}"/>'),
    'm_camera': f('M16 9h16l4 6h5a4 4 0 0 1 4 4v18a4 4 0 0 1-4 4H7a4 4 0 0 1-4-4V19a4 4 0 0 1 4-4h5z', V) + f('M16 9h16l4 6h5a4 4 0 0 1 4 4v3L3 26v-7a4 4 0 0 1 4-4h5z', '#c9a6ff') + f'<circle cx="24" cy="27" r="9.500" fill="{W}"/><circle cx="24" cy="27" r="6" fill="{A}"/>' + f('M24 21a6 6 0 0 1 6 6h-6z', K),
    'm_sound': f('M4 18h9l12-10v32L13 30H4z', V) + f('M4 18h9l12-10v16H4z', '#c9a6ff') + line('M31 17c4 4 4 10 0 14M36.500 12c7 7 7 17 0 24', T, 3.600),
    'm_java': f('M8 25h27v8a11 11 0 0 1-11 11h-5A11 11 0 0 1 8 33z', '#e8643a') + f('M8 25h27L10 38a10 10 0 0 1-2-5z', '#ffb08f') + line('M35 28h3a4 4 0 0 1 0 9h-4', '#e8643a', 3.200) + line('M17 20c-5-5 5-7 1-14M26 20c-5-5 5-7 1-14', B, 3.200),
    'm_vim': f('M24 3 45 24 24 45 3 24z', '#1f9a55') + f('M24 3 45 24H24z', M) + f('M10 11h11v4h-2v11l10-11h-3v-4h12v4L19 37h-5V15h-4z', W),
    'm_nvim': f('M7 14 16 5v37l-9-9z', B) + f('M32 5l9 9v19l-9 10z', '#6fbf5a') + f('M16 5l25 33-9 5L7 14z', '#8fd67a'),
    'm_micro': disc(V, '#c9a6ff', '#5f3aa8') + line('M17 15v20M17 26c0 5 10 5 10-1V15v11c0 3 2 4 5 3', W, 3.800),
    'm_edit': page(A, B, f('M14 21h14v3H14zM14 28h9v3h-9z', W) + f('M44 21 28 38l-3 6 6-3 16-17z', S)),
    'm_meld': f('M5 7h18v34H5z', T) + f('M25 7h18v34H25z', B) + f('M5 7h18L5 24zM43 7H25l18 17z', W, 'fill-opacity=".45"') + f('M14 18l12 6-12 6z', S),
    'm_cmake': f('M24 4 24 30 4 42z', B) + f('M24 4 44 42 27 32z', J) + f('M4 42l20-12 20 12z', G),
    'm_qt': tile('#2fae5a', '#a3ecb9', '#1a7a3c') + f('M14 24a10 10 0 1 1 17 7l4 4-3 3-5-5a10 10 0 0 1-13-9zm5 0a5 5 0 1 0 10 0 5 5 0 0 0-10 0z', W),
    'm_design': f('M6 38 38 6l5 5L11 43H6z', S) + f('M38 6l5 5L11 43z', T) + f('M5 9l5-5 34 34-5 5z', A, 'fill-opacity=".8"'),
    'm_font': tile('#2fae5a', '#a3ecb9', '#1a7a3c') + f('M12 12h24v6h-3v-2h-6v18h3v3H18v-3h3V16h-6v2h-3z', W),
    'm_wine': f('M12 4h24c2 12-2 22-12 22S10 16 12 4z', '#d9e9ef') + f('M11.600 12h24.800C36 20 32 26 24 26S12 20 11.600 12z', '#b0223f') + f('M24 12h12.400C36 20 32 26 24 26z', '#ee4f6b') + f('M22 26h4v13h-4z', C) + f('M13 39h22v5H13z', K),
    'm_lightning': disc(B, K, '#2450b8') + f('M27 6 13 26h9l-3 16 16-21h-10z', S),
    'm_shell': f('M24 42C10 36 3 26 6 14c4-6 9-8 18-9 9 1 14 3 18 9 3 12-4 22-18 28z', '#e0b48a') + f('M24 42 18 5.800C20 5.300 22 5 24 5zM24 42C14 34 9 24 10 9.500l4-2.200zM24 42l10-34.700 4 2.200C39 24 34 34 24 42z', '#fff1dc') + f('M16 38h16l-3 6H19z', T),
    'm_box': f('M24 4 43 14v21L24 45 5 35V14z', '#1fa968') + f('M24 4 43 14 24 24 5 14z', M) + f('M24 24l19-10v21L24 45z', G), 'm_box_warm': f('M24 4 43 14v21L24 45 5 35V14z', '#ef8a1d') + f('M24 4 43 14 24 24 5 14z', '#ffe0a3') + f('M24 24l19-10v21L24 45z', T),
    'm_cachy': f('M30 5 41 11l-6 9H22l-6 7 6 8h15l-9 9H16L4 27 16 6z', '#12b7a6') + f('M30 5 41 11l-6 9H22L16 6z', '#7ff0dc') + f('M4 27h12l6 8-6 9z', '#0c8f86') + f'<circle cx="39" cy="26" r="4" fill="{A}"/><circle cx="43" cy="17" r="2.400" fill="{K}"/>',
    'm_update': f('M30 5 41 11l-6 9H22l-6 7 6 8h15l-9 9H16L4 27 16 6z', '#12b7a6') + f('M30 5 41 11l-6 9H22L16 6z', '#7ff0dc') + f'<circle cx="35" cy="33" r="10" fill="{G}"/>' + line('M30.500 33l3.500 3.500 6-7', W, 3),
    'm_kernel': f('M8 4h11v40H8z', '#1fa968') + f('M19 24 32 4h12L30 24z', M) + f('M19 24h11l14 20H32z', G) + f('M8 4h11v20H8z', '#7ff0c0'),
    'm_info': disc(B, K, '#2450b8') + f'<circle cx="24" cy="14" r="3.600" fill="{W}"/>' + f('M20.500 21h7v15h-7z', W), 'm_help': disc(S, '#ffe0a3', T) + line('M18 18c0-8 13-8 13 0 0 5-7 5-7 10', W, 4) + f'<circle cx="24" cy="35" r="2.800" fill="{W}"/>',
    'm_bug': f('M24 12a12 14 0 0 1 12 14c0 9-5 17-12 17S12 35 12 26a12 14 0 0 1 12-14z', J) + f('M24 12a12 14 0 0 1 12 14H24z', '#ff8a7d') + f('M17 12a7 7 0 0 1 14 0z', N) + line('M12 22 5 17M12 29H4M13 36l-7 5M36 22l7-5M36 29h8M35 36l7 5', J, 2.800),
    'm_menu': f'<rect x="5" y="5" width="38" height="38" rx="9" fill="{K}"/>' + f('M5 14a9 9 0 0 1 9-9h7v38h-7a9 9 0 0 1-9-9z', B) + f('M25 13h13v4H25zM25 22h13v4H25zM25 31h9v4h-9z', W) + f'<circle cx="13" cy="15" r="3" fill="{S}"/><circle cx="13" cy="24" r="3" fill="{T}"/><circle cx="13" cy="33" r="3" fill="{M}"/>',
    'm_plasma': f('M24 6 44 24 24 42l-6-5 14-13L18 11z', B) + f('M24 6 44 24H32L18 11z', K) + f'<circle cx="9" cy="14" r="4.500" fill="{T}"/><circle cx="7" cy="27" r="3.600" fill="{G}"/><circle cx="12" cy="38" r="4.500" fill="{S}"/>',
    'm_search': f'<circle cx="20" cy="20" r="16" fill="{B}"/>' + f('M20 4a16 16 0 0 1 16 16H20z', K) + f'<circle cx="20" cy="20" r="9.500" fill="#e9f6ff"/>' + f('m30 34 4-4 11 11-4 4z', S), 'm_screen': screen(B, K, f('M10 28 20 17l6 6 5-5 8 10z', S)), 'm_wall': screen(V, '#c9a6ff', f'<circle cx="16" cy="17" r="4" fill="{S}"/>' + f('M8 31 21 19l7 7 4-3 9 8z', T)),
    'm_keyboard': f'<rect x="3" y="11" width="42" height="26" rx="6" fill="{B}"/>' + f('M9 11h30a6 6 0 0 1 6 6v4L3 25v-8a6 6 0 0 1 6-6z', K) + ''.join(f'<rect x="{8 + 8.400 * (k % 4):.1f}" y="{16 + 7 * (k // 4)}" width="6" height="5" rx="1.300" fill="{W}"/>' for k in range(8)) + f('M14 30h20v4H14z', S),
    'm_mouse': f'<rect x="11" y="3" width="26" height="42" rx="13" fill="{A}"/>' + f('M24 3a13 13 0 0 1 13 13v5H24z', K) + f('M11 21h13V3a13 13 0 0 0-13 13z', '#8fe9e4') + f'<rect x="21.500" y="9" width="5" height="10" rx="2.500" fill="{T}"/>',
    'm_session': f('M24 2c8 6 11 15 9 28H15C13 17 16 8 24 2z', K) + f('M24 2c8 6 11 15 9 28h-9z', B) + f('M15 21 6 31v8l9-6zM33 21l9 10v8l-9-6z', T) + f('M19 32h10l-5 13z', S) + f'<circle cx="24" cy="17" r="4.500" fill="{W}"/>',
    'm_palette': f('M24 4c12 0 20 7 20 17 0 8-6 9-11 9-4 0-5 3-3 6s0 8-6 8C12 44 4 35 4 24S13 4 24 4z', '#ffd9a8') + f('M24 4c12 0 20 7 20 17L24 24z', '#fff1dc') + f'<circle cx="14" cy="19" r="4" fill="{J}"/><circle cx="24" cy="12.500" r="4" fill="{S}"/><circle cx="34.500" cy="18" r="4" fill="{G}"/><circle cx="13" cy="30" r="4" fill="{B}"/>',
    'm_windows': f('M4 8h26v22H4z', B) + f('M4 8h26v6H4z', K) + f('M18 19h26v22H18z', T) + f('M18 19h26v6H18z', S), 'm_spaces': f('M5 5h18v18H5z', B) + f('M25 5h18v18H25z', K) + f('M5 25h18v18H5z', A) + f('M25 25h18v18H25z', S),
    'm_star': f('M24 3l6 14 15 1.500L33.500 28 37 43l-13-8-13 8 3.500-15L3 18.500 18 17z', S) + f('M24 3l6 14 15 1.500L24 25z', '#ffe08a') + f('M24 25v10l-13 8 3.500-15z', T),
    'm_person': disc(B, K, '#2450b8') + f'<circle cx="24" cy="12.500" r="3.800" fill="{W}"/>' + f('M12 18.500l9 1.500v6l-3 11h4l2-7 2 7h4l-3-11v-6l9-1.500v-3L24 18l-12-2.500z', W),
    'm_colors': f'<circle cx="17" cy="17" r="12.500" fill="{J}"/><circle cx="31" cy="17" r="12.500" fill="{G}"/><circle cx="24" cy="30" r="12.500" fill="{B}"/>',
    'm_doors': f('M6 6h16v16H6z', J) + f('M26 6h16v16H26z', G) + f('M6 26h16v16H6z', V) + f('M26 26h16v16H26z', S) + f('M11 10.500l7 3.500-7 3.500zM30 10h8v8h-8zM10 30h8v2.500h-8zM10 35h8v2.500h-8z', W),
    'm_bell': f('M24 4a13 13 0 0 1 13 13c0 12 3 14 6 18H5c3-4 6-6 6-18A13 13 0 0 1 24 4z', S) + f('M24 4a13 13 0 0 1 13 13c0 12 3 14 6 18H24z', '#ffe08a') + f('M18 37h12a6 6 0 0 1-12 0z', T),
    'm_battery': f('M18 3h12v5H18z', C) + f'<rect x="11" y="7" width="26" height="38" rx="6" fill="{N}"/>' + f('M11 22h26v17a6 6 0 0 1-6 6H17a6 6 0 0 1-6-6z', G) + f('M11 22h26L11 36z', M) + f('M26 14 17 28h6l-2 10 10-14h-6z', S),
    'm_exit': f('M8 5h20v38H8z', T) + f('M8 5h20L8 26z', '#ffb08f') + f('M24 20h10v-7l12 11-12 11v-7H24z', J),
    'm_panel': f'<rect x="4" y="7" width="40" height="34" rx="7" fill="{K}"/>' + f('M4 29h40v5a7 7 0 0 1-7 7H11a7 7 0 0 1-7-7z', B) + ''.join(f'<rect x="{9 + 8 * k}" y="32.500" width="5.500" height="5" rx="1.300" fill="{c}"/>' for k, c in enumerate((S, T, W, M))),
    'm_dbus': f('M12 21h24v6H12z', C) + f'<circle cx="11" cy="24" r="8" fill="{G}"/><circle cx="37" cy="24" r="8" fill="{A}"/>' + f'<circle cx="24" cy="24" r="8.500" fill="{S}"/>' + f('M24 15.500a8.500 8.500 0 0 1 8.500 8.500H24z', '#ffe08a'),
    'm_gps': f('M24 2c9 0 16 7 16 16 0 11-9 15-16 28C17 33 8 29 8 18 8 9 15 2 24 2z', J) + f('M24 2c9 0 16 7 16 16H24z', '#ff8a7d') + f'<circle cx="24" cy="18" r="7" fill="{W}"/><circle cx="24" cy="18" r="3.500" fill="{B}"/>',
    'm_vulkan': f('M4 30C10 14 32 8 44 20 30 14 18 20 14 32z', J) + f('M4 30C10 14 32 8 44 20 30 14 16 18 4 30z', '#ff8a7d') + f('M18 24h7l3 9 6-9h7L30 42h-5z', '#c8323a'),
    'm_castle': f('M5 14h6v4h5v-4h5V6h6v8h5v4h5v-4h6v29H5z', '#e0a860') + f('M24 6h3v8h5v4h5v-4h6v29H24z', S) + f('M18 43V32a6 6 0 0 1 12 0v11z', '#a0522d') + f('M24 1l9 3-9 3z', J),
    'm_tree_map': f('M5 5h23v24H5z', G) + f('M30 5h13v13H30z', S) + f('M30 20h13v23H30z', B) + f('M5 31h11v12H5z', T) + f('M18 31h10v12H18z', V) + f('M5 5h23L5 20z', M),
    'm_occt': f('M15 5h30l-7 38H5l2-9h23l4-20H22l-3 14h-8z', '#e0263a') + f('M15 5h30l-3 15H33l1-6H22z', '#ff8a7d'),
    'm_restore': f'<circle cx="24" cy="25" r="19" fill="{G}"/>' + f('M24 6a19 19 0 0 1 19 19H24z', M) + f'<circle cx="24" cy="25" r="11.500" fill="#e9fff6"/>' + line('M24 18v8l6 3', '#143645', 3) + f('M3 6l13 1-7 11z', S),
    'm_archive': f('M5 5h38v10H5z', T) + f('M8 15h32v28H8z', S) + f('M8 15h32L8 34z', '#ffe08a') + f('M18 20h12v5H18z', W),
    'm_git': f('M24 2 46 24 24 46 2 24z', '#ee5a3a') + f('M24 2 46 24H24z', '#ffb08f') + line('M18 14l6 6v14m0-12 8 6', W, 3) + f'<circle cx="24" cy="35" r="3.600" fill="{W}"/><circle cx="33" cy="28" r="3.600" fill="{W}"/><circle cx="17" cy="13" r="3.600" fill="{W}"/>',
    'm_copy': f('M4 4h26v30H4z', B) + f('M4 4h26L4 22z', K) + f('M18 14h26v30H18z', G) + f('M18 14h26L18 32z', M), 'm_health': f('M24 44C8 32 3 24 4 15 5 5 19 3 24 13 29 3 43 5 44 15c1 9-4 17-20 29z', R) + f('M24 13C29 3 43 5 44 15c1 9-4 17-20 29z', '#ff9ac6') + line('M9 24h8l3-6 5 12 3-6h11', W, 3),
    'm_flow': f('M12 12h24v4H12zM12 32h24v4H12zM34 14h4v20h-4z', C) + f'<circle cx="11" cy="14" r="8" fill="{T}"/><circle cx="36" cy="14" r="8" fill="{S}"/><circle cx="36" cy="34" r="8" fill="{G}"/><circle cx="11" cy="34" r="8" fill="{V}"/>',
    'm_mic': f'<rect x="16" y="3" width="16" height="27" rx="8" fill="{R}"/>' + f('M24 3a8 8 0 0 1 8 8v8H24z', '#ff9ac6') + line('M9 22c0 20 30 20 30 0', V, 3.800) + f('M22 37h4v8h-4z', V), 'm_sofa': f('M10 12a6 6 0 0 1 6-6h16a6 6 0 0 1 6 6v14H10z', V) + f('M24 6h8a6 6 0 0 1 6 6v14H24z', '#c9a6ff') + f('M3 22a5 5 0 0 1 10 0v6h22v-6a5 5 0 0 1 10 0v16H3z', R) + f('M7 38h6v5H7zM35 38h6v5h-6z', S),
    'm_wheel': f'<circle cx="24" cy="24" r="20" fill="{A}"/>' + ''.join(f('M24 24V4a20 20 0 0 1 14.100 5.900z', c, f'transform="rotate({45 * k} 24 24)"') for k, c in enumerate((K, B, V, R, T, S, M, G))) + f'<circle cx="24" cy="24" r="8" fill="{W}"/>',
    'm_agents': f'<circle cx="24" cy="12" r="8" fill="{S}"/><circle cx="11" cy="30" r="8" fill="{A}"/><circle cx="37" cy="30" r="8" fill="{R}"/>' + f('M18 23h12l5 6-5 14H18l-5-14z', V),
    'm_term': term(G), 'm_term_blue': term(K), 'm_term_warm': term(T), 'm_term_violet': term('#c9a6ff'), 'm_term_teal': term('#8fe9e4', T), 'm_legacy': f('M24 4 6 10v13c0 11 8 18 18 21z', '#7f8fe8') + f('M24 4l18 6v13c0 11-8 18-18 21z', '#4a59c0') + line('M15 18l7 6-7 6M25 31h8', W, 3.400),
    'm_folder_teal': f('M5 12a4 4 0 0 1 4-4h10l5 6h15a4 4 0 0 1 4 4v18a4 4 0 0 1-4 4H9a4 4 0 0 1-4-4z', '#148a98') + f('M5 22h38v14a4 4 0 0 1-4 4H9a4 4 0 0 1-4-4z', '#8fe9e4'), 'm_folder_warm': f('M5 12a4 4 0 0 1 4-4h10l5 6h15a4 4 0 0 1 4 4v18a4 4 0 0 1-4 4H9a4 4 0 0 1-4-4z', '#ef8a1d') + f('M5 22h38v14a4 4 0 0 1-4 4H9a4 4 0 0 1-4-4z', '#ffd38a'),
    **{'m_' + k: page(a, b, sheet(k)) for k, a, b in (('writer', '#2a78c8', '#1a559a'), ('calc', '#2fae5a', '#1a7a3c'), ('impress', '#ee6a3a', '#b8431f'), ('draw', '#f0b22a', '#c98412'), ('math', '#d8325f', '#9b1f45'), ('base', '#9b4fd0', '#6a2f9a'), ('start', '#9fb4bd', '#6f8791'))},
}
# Trozo del nombre del programa → su pieza. Manda la primera que case, así que lo concreto va antes.
RULES = [r.split(':') for r in (
    'dolphin:archivos konsole:terminal avahi:m_net whatsapp:m_whatsapp chatgpt:m_chatgpt openai:m_chatgpt codex:m_chatgpt claude:m_claude gemini:m_gemini web-mail-google:correo gmail:correo outlook:correo proton-me:correo web-calendar-google:calendario web-photos-google:fotos web-maps:m_maps google-com-maps:m_maps web-drive-google:m_drive web-docs-google:m_writer youtube:m_youtube '
    'chrome:m_chrome chromium:m_chrome firefox:m_firefox torbrowser:m_tor discord:m_discord steam:m_steam spotify:m_spotify netflix:m_netflix primevideo:m_prime disneyplus:m_prime hbomax:m_prime web-max-com:m_prime twitch:m_twitch instagram:m_instagram facebook:m_facebook web-x-com:m_x twitter:m_x reddit:m_reddit linkedin:m_linkedin tiktok:m_tiktok github-com:m_github amazon:m_amazon notion:m_notion '
    'telegram:telegram simplescan:m_scanner vlc:m_vlc mpv:m_mpv cosmicplayer:m_play obsproject:m_obs blender:m_blender gimp:m_gimp krita:m_krita kdenlive:m_kdenlive code-oss:m_code visualstudio:m_code vscodium:m_vscodium antigravity:m_antigravity obsidian:m_obsidian filezilla:m_filezilla wireshark:m_wireshark qbittorrent:m_torrent onionshare:m_onion remmina:m_remote calibre-gui:m_calibre calibre:m_book '
    'libreoffice-writer:m_writer libreoffice-calc:m_calc libreoffice-impress:m_impress libreoffice-draw:m_draw libreoffice-math:m_math libreoffice-base:m_base libreoffice:m_start gparted:m_partition btrfs:m_tree kdiskmark:m_gauge btop:m_bars htop:m_bars nvtop:m_bars amdgpu_top:m_gpu lact:m_gpu systemmonitor:m_pulse cosmicmonitor:m_pulse cpu-x:m_chip coolercontrol:m_fan openrgb:m_rgb rog-control:m_rog '
    'discover:m_store cosmicstore:m_store kernelmanager:m_kernel scx-manager:m_gear_violet cachyos-hello:m_cachy cachyos-pi:m_box arch-update:m_update shelly:m_shell nm-connection:m_net bssh:m_net bvnc:m_net web-browser:m_globe settings-manager:m_sliders cups:m_printer kdeconnect:m_phone scrcpy:m_android spectacle:capturas screenshot:capturas qv4l2:m_camera qvidcap:m_camera pavucontrol:m_sound '
    'jconsole:m_java jshell:m_java nvim:m_nvim vim:m_vim micro:m_micro cosmicedit:m_edit kate:m_edit meld:m_meld cmake:m_cmake qdbusviewer:m_dbus designer:m_design linguist:m_globe assistant:m_help qt6ct:m_palette winetricks:m_wine wine:m_wine zaproxy:m_lightning limine:m_restore kinfocenter:m_info drkonqi:m_bug kmenuedit:m_menu plasma-welcome:m_plasma emojier:emojis occt:m_occt lstopo:m_tree_map 0ad:m_castle vkcube:m_vulkan xgps:m_gps '
    'agora-legacy:m_legacy nimbo-centro:agora nimbo-piloto:agora agoraia:agora alacritty:m_term_warm yakuake:m_term_blue foot:m_term_violet cosmicterm:m_term_teal terminal:m_term thunar:m_folder_warm file-manager:m_folder_warm cosmicfiles:m_folder_teal kdesystemsettings:m_gear_blue systemsettings:m_gear_blue cosmicsettings:m_gear '
    'xfce4-about:m_star accessibility:m_person appfinder:m_search xfce4-run:m_search color-settings:m_colors mail-reader:correo mime-settings:m_doors notifyd:m_bell power-manager:m_battery session-logout:m_exit settings-editor:m_sliders backdrop:m_wall display-settings:m_screen keyboard:m_keyboard mouse:m_mouse session-settings:m_session ui-settings:m_palette wmtweaks:m_gear_warm wm-settings:m_windows workspaces:m_spaces panel-preferences:m_panel '
    'taller-agentes:m_agents taller-archivo:m_archive taller-consola:m_term taller-contenedores:m_box taller-controles:m_sliders taller-copias:m_copy taller-cuaderno:notas taller-curro:encargos taller-diagnostico:m_health taller-dictado:m_mic taller-enlace:conexiones taller-estacion:m_wheel taller-flujos:m_flow taller-git:m_git taller-juegos:juegos taller-localizar:m_search taller-mesas:taller taller-red:m_net taller-rueda:m_wheel taller-salud:m_health taller-sofa:m_sofa taller-versiones:m_restore taller-voz:m_mic').split()]


def piece(app):
    """El nombre de su pieza de vidrio, o '' si no la conozco."""
    low = app.lower()
    return next((name for part, name in RULES if part in low), '')


def known(app, names):
    """Lo mismo, contando los programas de Ágora, que se llaman como su pieza."""
    low = app.lower().removesuffix('.desktop')
    mine = low.removeprefix('org.nimbo.')
    return mine if mine != low and mine in names else piece(low)
