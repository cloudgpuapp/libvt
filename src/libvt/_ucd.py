"""Generated two-stage Unicode 17.0.0 width and UAX #29 table.

Regenerate with ``uv run python scripts/generate_ucd.py``.

Packed 16-bit entry layout in ``_STAGE2``:
- bits ``0..1``: cell width (``0``, ``1``, or ``2``)
- bits ``2..5``: ``Grapheme_Cluster_Break`` property ID (``0..13``)
- bits ``6..7``: ``Indic_Conjunct_Break`` property ID (``0..3``)
- bit ``8``: ``Extended_Pictographic``
- bit ``9``: ``Emoji_Modifier``
- bit ``10``: ``emoji-variation-sequences.txt`` ``FE0E``/``FE0F`` base
- bit ``11``: BiDi control / spoofing codepoint
- bit ``12``: ``East_Asian_Width=A`` Ambiguous (excluding ``U+FFFD``)
"""

from __future__ import annotations

import array
import base64
import enum
import re
import sys
import typing as t
import zlib

if t.TYPE_CHECKING:
    from libvt.config import AmbiguousWidth, Profile


class WidthRole(enum.IntEnum):
    """Column occupancy role of a terminal grid cell."""

    NARROW = 0
    WIDE = 1
    SPACER_TAIL = 2
    SPACER_HEAD = 3


GCB_OTHER = 0
GCB_CR = 1
GCB_LF = 2
GCB_CONTROL = 3
GCB_EXTEND = 4
GCB_ZWJ = 5
GCB_REGIONAL_INDICATOR = 6
GCB_PREPEND = 7
GCB_SPACING_MARK = 8
GCB_L = 9
GCB_V = 10
GCB_T = 11
GCB_LV = 12
GCB_LVT = 13

INCB_NONE = 0
INCB_LINKER = 1
INCB_CONSONANT = 2
INCB_EXTEND = 3

EXT_PICT_BIT = 1 << 8
EMOJI_MOD_BIT = 1 << 9
EMOJI_VS_BASE_BIT = 1 << 10
BIDI_SPOOF_BIT = 1 << 11
EA_AMBIGUOUS_BIT = 1 << 12

CLUSTER_NONE = 0
_ACTIVE_BIT = 1

UNICODE_VERSION = "17.0.0"
EXPANDED_UCD_SHA256 = "cafb230a80169df929c453c3d6133908c6c91935cc3b9805003124f3618c0091"

SAFE_NARROW_BMP_RE: t.Final[re.Pattern[str]] = re.compile(
    r"[ -~\xa0-\xa8\xaa-\xac\xaf-\u02ff\u0370-\u0482\u048a-\u0590\u05be\u05c0"
    r"\u05c3\u05c6\u05c8-\u05ff\u0606-\u060f\u061b\u061d-\u064a\u0660-\u066f\u"
    r"0671-\u06d5\u06de\u06e5\u06e6\u06e9\u06ee-\u070e\u0710\u0712-\u072f\u074"
    r"b-\u07a5\u07b1-\u07ea\u07f4-\u07fc\u07fe-\u0815\u081a\u0824\u0828\u082e-"
    r"\u0858\u085c-\u088f\u0892-\u0896\u08a0-\u08c9\u0904-\u0914\u093d\u0950\u"
    r"0960\u0961\u0964-\u0977\u0980\u0984-\u0994\u09a9\u09b1\u09b3-\u09b5\u09b"
    r"a\u09bb\u09bd\u09c5\u09c6\u09c9\u09ca\u09ce-\u09d6\u09d8-\u09db\u09de\u0"
    r"9e0\u09e1\u09e4-\u09ef\u09f2-\u09fd\u09ff\u0a00\u0a04-\u0a3b\u0a3d\u0a43"
    r"-\u0a46\u0a49\u0a4a\u0a4e-\u0a50\u0a52-\u0a6f\u0a72-\u0a74\u0a76-\u0a80"
    r"\u0a84-\u0a94\u0aa9\u0ab1\u0ab4\u0aba\u0abb\u0abd\u0ac6\u0aca\u0ace-\u0a"
    r"e1\u0ae4-\u0af8\u0b00\u0b04-\u0b14\u0b29\u0b31\u0b34\u0b3a\u0b3b\u0b3d\u"
    r"0b45\u0b46\u0b49\u0b4a\u0b4e-\u0b54\u0b58-\u0b5b\u0b5e\u0b60\u0b61\u0b64"
    r"-\u0b70\u0b72-\u0b81\u0b83-\u0bbd\u0bc3-\u0bc5\u0bc9\u0bce-\u0bd6\u0bd8-"
    r"\u0bff\u0c05-\u0c14\u0c29\u0c3a\u0c3b\u0c3d\u0c45\u0c49\u0c4e-\u0c54\u0c"
    r"57\u0c5b-\u0c61\u0c64-\u0c80\u0c84-\u0cbb\u0cbd\u0cc5\u0cc9\u0cce-\u0cd4"
    r"\u0cd7-\u0ce1\u0ce4-\u0cf2\u0cf4-\u0cff\u0d04-\u0d14\u0d3d\u0d45\u0d49\u"
    r"0d4f-\u0d56\u0d58-\u0d61\u0d64-\u0d80\u0d84-\u0dc9\u0dcb-\u0dce\u0dd5\u0"
    r"dd7\u0de0-\u0df1\u0df4-\u0e30\u0e32\u0e3b-\u0e46\u0e4f-\u0eb0\u0eb2\u0eb"
    r"d-\u0ec7\u0ecf-\u0f17\u0f1a-\u0f34\u0f36\u0f38\u0f3a-\u0f3d\u0f40-\u0f70"
    r"\u0f85\u0f88-\u0f8c\u0f98\u0fbd-\u0fc5\u0fc7-\u0fff\u1040-\u104f\u1090-"
    r"\u1099\u109e-\u10ff\u1200-\u135c\u1360-\u1711\u1716-\u1731\u1735-\u1751"
    r"\u1754-\u1771\u1774-\u177f\u17d4-\u17dc\u17de-\u180a\u1810-\u1884\u1887-"
    r"\u18a8\u18aa-\u191f\u192c-\u192f\u193c-\u1a16\u1a1c-\u1a1f\u1a5f\u1a7d\u"
    r"1a7e\u1a80-\u1aaf\u1ade\u1adf\u1aec-\u1aff\u1b05-\u1b0a\u1b0d-\u1b12\u1b"
    r"4d-\u1b6a\u1b74-\u1b7f\u1bb0-\u1bba\u1bbe-\u1be5\u1bf4-\u1c23\u1c38-\u1c"
    r"cf\u1cd3\u1ce9-\u1cec\u1cee-\u1cf3\u1cf5\u1cf6\u1cfa-\u1dbf\u1e00-\u200a"
    r"\u2010-\u2027\u202f-\u203b\u203d-\u2048\u204a-\u205f\u2070-\u20cf\u20f1-"
    r"\u2121\u2123-\u2138\u213a-\u2193\u219a-\u21a8\u21ab-\u2319\u231c-\u2327"
    r"\u232b-\u23ce\u23d0-\u23e8\u23f4-\u23f7\u23fb-\u24c1\u24c3-\u25a9\u25ac-"
    r"\u25b5\u25b7-\u25bf\u25c1-\u25fa\u25ff\u2605-\u260d\u260f\u2610\u2612\u2"
    r"613\u2616\u2617\u2619-\u261c\u261e\u261f\u2621\u2624\u2625\u2627-\u2629"
    r"\u262b-\u262d\u263b-\u263f\u2641\u2643-\u2647\u2654-\u265e\u2661\u2662\u"
    r"2664\u2667\u2669-\u267a\u267c\u267d\u2680-\u2689\u2690\u2691\u2698\u269a"
    r"\u269d-\u269f\u26a2-\u26a6\u26a8\u26a9\u26ac-\u26af\u26b2-\u26bc\u26bf-"
    r"\u26c3\u26c6\u26c7\u26c9-\u26cd\u26d0\u26d2\u26d5-\u26e8\u26eb-\u26ef\u2"
    r"6f6\u26fb\u26fc\u26fe-\u2701\u2703\u2704\u2706\u2707\u270e\u2710\u2711\u"
    r"2713\u2715\u2717-\u271c\u271e-\u2720\u2722-\u2727\u2729-\u2732\u2735-\u2"
    r"743\u2745\u2746\u2748-\u274b\u274d\u274f-\u2752\u2756\u2758-\u2762\u2765"
    r"-\u2794\u2798-\u27a0\u27a2-\u27af\u27b1-\u27be\u27c0-\u2933\u2936-\u2b04"
    r"\u2b08-\u2b1a\u2b1d-\u2b4f\u2b51-\u2b54\u2b56-\u2cee\u2cf2-\u2d7e\u2d80-"
    r"\u2ddf\u2e00-\u2e7f\u2e9a\u2ef4-\u2eff\u2fd6-\u2fef\u303f\u3040\u3097\u3"
    r"098\u3100-\u3104\u3130\u318f\u31e6-\u31ee\u321f\u3248-\u324f\ua48d-\ua48"
    r"f\ua4c7-\ua66e\ua673\ua67e-\ua69d\ua6a0-\ua6ef\ua6f2-\ua801\ua803-\ua805"
    r"\ua807-\ua80a\ua80c-\ua822\ua828-\ua82b\ua82d-\ua87f\ua882-\ua8b3\ua8c6-"
    r"\ua8df\ua8f2-\ua8fe\ua900-\ua925\ua92e-\ua946\ua954-\ua95f\ua97d-\ua97f"
    r"\ua984-\ua988\ua98c-\ua98e\ua9c1-\ua9df\ua9e6\ua9f0-\ua9f9\ua9ff-\uaa28"
    r"\uaa37-\uaa42\uaa44-\uaa4b\uaa4e-\uaa5f\uaa70\uaa74-\uaa79\uaa80-\uaaaf"
    r"\uaab1\uaab5\uaab6\uaab9-\uaabd\uaac0\uaac2-\uaadf\uaaf0-\uaaf4\uaaf7-\u"
    r"abbf\uabdb-\uabe2\uabeb\uabee-\uabff\ud7a4-\ud7af\ud7c7-\ud7ca\ud7fc-\ud"
    r"7ff\ue000-\uf8ff\ufb00-\ufb1d\ufb1f-\ufdff\ufe1a-\ufe1f\ufe53\ufe67\ufe6"
    r"c-\ufefe\uff00\uff61-\uff9d\uffa0-\uffdf\uffe7-\uffef\ufffc-\uffff]+"
)

_PACKED_B85 = (
    "c-rk<1)t<J6n`xnSYQ{*!2k!l&^zEb91b|_aQDI8-Q9J*Vc^FHqEnf8nzpIG{(mEFlk{0$q!Bm_$"
    "q_&ZC&3mFI2lfXZ8#N9gVSLLcHs;-6CyYZ4#3&TXN_}U0q4Sba6TM_3(_kW!XE6yMQ}01a0m`3S1"
    "w6Dm%?Rm1TKf8a0OfmSHabj$2AGp*CwCq;Ci?Lj=_y^6Wk2P;TE_RZu53_JKQ1RL}je0y))I_U2u"
    "2ueGl9V_vQM{aDV#!06Yi}!Nc$fJPMD&<M0GL2~WY(u!LveS$GbfhZo>QA)XB{Iftx@mz688z^lp"
    "kYsu&J+WLG0-t<7*TS-c9!#kQg?>fbQFZsL=AHavg)sMLUA1AzilKg%OpTXzJ?-%f;5cVth8oq&V"
    ";XC*qet;k0C-@nDNv{8z;<p*(OoSP~qYP%Q{{sjF0)apv5C{YUfj}S-2n1rX_yhigzbrrrO&cc=G"
    "sfR2gPH4pM}zJ3drNyyMv!4E01jKie-$tk>@-G_N)+(lQ9!c)$-PB>C4>GyPfw(wQ4SGFXZ#hGE("
    ";k6vH0hUl$#N0!bFCUk><WiqmF~fcm)(WnJJB|^o<Qs$!8vj8r~lhmtqbEZO&73a0AeZ!;5Ch0Lr"
    "<~`2FUusAqJNzrEWGVlrscH_<%(fIIINdmP-kPinW@!;pD-N>jDOJ?Tmy*peSVw%1sKy_MR7@f5?"
    "L#7EBH{g%#`$@kjitxNw{O|IRSID3stqS%3|l{c)Px0YO-LZv0cGX0jNA*aQ>o*UHoG=GjS{sYaq"
    "m_o2A`FZ|>Tq4Eq(wb-alx_U4HcvOD=Bj_+HqPsxw|qH|H!pwe>G-z)Kzkl2Hmlk{qs65EG9KM>f"
    "b6&9p7^J^CvdZW(cik-e_*lyzUzn?_e}b6{=cw`E-0mzr}@$U%HXpD$=}O0h^5xbR~nDjtQ>Z=|2"
    "F&|6>NZ7>+jU+!R$|qt-d4fxcpxUo`-QO+W!*v9qoUN`gik3yoC5NBX-WUyjSgyn?sJZW;(&1I35"
    "4?ygX$7>r+L!PnULSZ}-TxukzM>dv7NC(D$kptPh=xX>xtZd9_s~`dBPhiqQONuz4;!_)yeZ8bO{"
    "ie`G1^Xe#bc!8;upIgSntW19hv?{^Sm?rldobXSAwOH<TaA7EGYAAO5AHuQ9})|{?CoTfFVZflF#"
    "b9ZKyzkGQUIz!(ObA8#d(5_>49Si;4=vBw6ZL!~J)fr-q2MrS62zk4WTD+^N{Y^V7JKGxD*mMMi{"
    "td9)$L^>6GifL*<8*Hc+8qDDTXa*qq+HG@N^EN3qB)1=_eqqiO?20jsMcjvU8CQxUw3xv!xZ18tF"
    ";o;!F)!SHW_KR0}=d}&2Ng7SqJP21R#%K--TV+*)9<9^N++iLBu$+n^ch>n~B9eSDl|`p0NZijk="
    "G9Vjs@b+U8D0Rv9jom^SW7EoqwPjhW^Rh#}qQSLmO#;9!qWtQ^*{H1}B$b<>U{>LROM$UcFem1df"
    "`q0@_vgUFGqNJ~vrN!D)R%jOnF{dtL&AyFBU&}`u(gb>ShU#Q_L*V;)nlp-v?dGACfB%x>mShO%_"
    "ZtU=_-@5h#B{f8yyyYBL#9e60zlFl9zJztj1McNZ>Jw70KsJb!T3$vQ5qv)3YVgI~f?pzeEs~W6J"
    "QV-4$Ul<zl40Z{qj8buBC^R#P%?Kkr&ph@KyML_Y$#_Or@9u>AWHdY^tNfJNIDaIK}d4Gl23lOe2"
    "%OfcCkKRrxcQ+7MtA<nZ|Rf1<PQ(0>`zkY$768&UNBQrx8A#kcd`cOdTA{wCZgErChCAMu!dVPOK"
    "(Fus%0<4H5Ue&<$0*59n!q1Ox)dNKI5ebANv@cMAw>pkAzg;gf&Fuyp9#zMF#gFCj68BjM;Qu<*E"
    "3w5hhzAGdVI?H|S`AGv>KU@|75&7&a@h)I=<!>{2XTxKq{(e@of`?<;*iL`dV2%Gycww{%^qqQ;O"
    "64bS&W_>)g)xIcS+}PGRsXudEoWG<Wo9}bQJ9VBwTxpdr+f0J&8G&J~C3Bp%dn9>I?Xxg+a~Z1fZ"
    "(of{jFZh7YD)q#XY%^2qHm_2^smlI5q(>8TSNFqJ%6Gve`9VfG1s-Bj=}L-z<3xB<6%6Ehw(5T#>"
    "03R5947xj5n@$C=WmJOzrDxt49{Gx?A@Vk9i-Hm_Lc|KQD3?qo)yN?+(jGDb$JI-Z--WM^aS6&IC"
    "q)_b0u75)5npf_i^ffwV3X0_Q#<P>Zvw>!2*y_yhayH|jW=`lF!K8L2oTrQ4C7U5vEFT#mrJNJmi"
    ")(!tWzC53bL7jehCKX<(v0k!5w+WPL-v3BJ5`p#ZS9e%GvefZqvMz<>YvQ)R(?tZJ*xU}&fcaY0s"
    "?JgAADBXQwr(1qMTsmUE!Z?nlUB2bKiS>p0cCELpYWY9ze1BlJ|1-b;x48ei`<_=tES(I>WMY~#6"
    "6D`Lcd%g^lXsLAXNtt!jJowM*mU%>5Y0Z2_Y%~bS07pqm3@B9?azXHa!lPn^ByP`c1mlqoA&r~{d"
    "6s#8h3M?8jq%(zA^958@3h?TE~#y|Hw7em9}0S)O`EH@53n9)Yo;}IQ^hSxaK6j&BnKq;@bMx^~1"
    "HX`!T=Mq^Xoxme9u};hVyJ4)(qF@SWxGY9Xv$g%TOs+XcC=!);xc;lGzMy}^jJHJ<s_dvtwrfp%4"
    "{{eeh`udx(5jYnj!2!v}df0plJhZU5X?%uBU4zND%>Gk^}GVGLq_BuKM(MG+9Z?U435Qrh<(INN<"
    ")CZys9Nqki>nI?`?!C%aPWB7E_ZqH**q%FP|J&ydA&4Q*bjJM(&~gw{hG_+j!0Y}^Wi&LUzdRKaC"
    "0J@85LhC#)3d?)x2M*J>jTx(N2@~k>gnX|N`328W~n|XL7h~Q7s>(Kzisbui~8=e{5O~HT|Ucg)C"
    "jFz){MJGV;i68TB}n>^G)gf0|GHV>%lrGmg}g0v;maDd`cQ>)j!(8_}gd5C!(c(AmTa2;+TqrOh<"
    "XFvJf_{_?4jUDBBgL>E1GZ?`gA0U<zlummmzXZxxPIbbK6y>If4XOY*+)(DtJe=N{KAB$FJ;f5Du"
    "-^!y;S@@$TYhszO~K~ku?lg@&y<RCIMxrT&6?;y3PVLTR`=I5r=73r1HM7Y=*8LINlLy$5~GfHzk"
    "<=6fV3z+5ObcZ;`H6Wvl@hwP=2-2*jV-KO4K9OkelahGE@o9Q{BSz~ZEaciADx}>)UNqEFIJ;lhO"
    "RGUmOZ85nxlSd9W>+ASm9?fOg;!|MJqftynQ0=1RM``WHeGfmUG<)qT0`sY9y7N@n}bOW$q}Vo)u"
    "tnAh%W(nO2u+pu<VVlxmpu3X?$YsvpK<`{>JW?97AiryU^#}{%+^_Rnl^iZ#Dh+J>2}Fcdzb#6*1"
    "=Wwb%S<ZQt7bXKCBGEo}&%yDY4W_c!0e0}niAec=4K+0Ox6?+3lx0CeQoojE9C(%3~HEa>I^JYpC"
    "~%K!fX3#-el"
)


def _unpack_tables() -> tuple[array.array[int], array.array[int]]:
    raw = zlib.decompress(base64.b85decode(_PACKED_B85))
    s1_len = int.from_bytes(raw[:4], "little")
    s1 = array.array("H")
    s1.frombytes(raw[4 : 4 + s1_len])
    s2 = array.array("H")
    s2.frombytes(raw[4 + s1_len :])
    if sys.byteorder != "little":
        s1.byteswap()
        s2.byteswap()
    return s1, s2


_STAGE1, _STAGE2 = _unpack_tables()


def ucd_lookup(cp: int) -> int:
    """Return packed 16-bit width and UAX #29 property word for codepoint *cp*."""
    if 0 <= cp <= 0x10FFFF:
        return _STAGE2[(_STAGE1[cp >> 8] << 8) | (cp & 0xFF)]
    return GCB_CONTROL << 2


def _pack_state(
    gcb: int,
    ri_odd: int,
    ep_state: int,
    incb_state: int,
    vs_base: int,
    has_spacing: int,
    multi_scalar: int,
) -> int:
    return (
        _ACTIVE_BIT
        | (gcb << 1)
        | (ri_odd << 5)
        | (ep_state << 6)
        | (incb_state << 8)
        | (vs_base << 10)
        | (has_spacing << 11)
        | (multi_scalar << 12)
    )


def init_cluster_state(cp: int, *, mode_2027: bool = True) -> int:
    """Return initial packed cluster state for base codepoint *cp*."""
    entry = ucd_lookup(cp)
    w = entry & 0b11
    gcb = (entry >> 2) & 0x0F
    incb = (entry >> 6) & 0x03
    ep = 1 if (entry & EXT_PICT_BIT) else 0
    vs_b = 1 if (entry & EMOJI_VS_BASE_BIT) else 0
    ri_odd = 1 if (mode_2027 and gcb == GCB_REGIONAL_INDICATOR) else 0
    incb_st = 1 if incb == INCB_CONSONANT else 0
    has_sp = 1 if w >= 1 else 0
    return _pack_state(gcb, ri_odd, ep, incb_st, vs_b, has_sp, 0)


def char_width(ch: str, *, ambiguous_width: AmbiguousWidth = 1) -> int:
    """Return terminal column width (``0``, ``1``, or ``2``) for *ch*.

    Parameters
    ----------
    ch : str
        Single Unicode character to measure.
    ambiguous_width : AmbiguousWidth
        Cell width assigned to ``East_Asian_Width=A`` Ambiguous characters
        excluding ``U+FFFD`` (``1`` Western default, ``2`` CJK legacy).

    Returns
    -------
    int
        Column width in ``{0, 1, 2}``.

    References
    ----------
    - `Unicode Standard Annex #11 — East Asian Width
      <https://www.unicode.org/reports/tr11/>`__
    - `tmux/tmux utf8.c (3.8)
      <https://github.com/tmux/tmux/blob/3.8/utf8.c#L558-L590>`__

    Examples
    --------
    >>> from libvt._ucd import char_width
    >>> char_width("a"), char_width("日")
    (1, 2)
    >>> char_width("Ω", ambiguous_width=1), char_width("Ω", ambiguous_width=2)
    (1, 2)
    """
    cp = ord(ch)
    if 0x20 <= cp <= 0x7E:
        return 1
    entry = ucd_lookup(cp)
    w = entry & 0b11
    if w == 1 and ambiguous_width == 2 and (entry & EA_AMBIGUOUS_BIT):
        return 2
    return w


def step_cluster(
    prev_state: int,
    cp: int,
    *,
    mode_2027: bool,
    vs15_narrows: bool = True,
    vs16_always_wide: bool = False,
    ambiguous_width: AmbiguousWidth = 1,
) -> tuple[bool, int, int]:
    """Evaluate UAX #29 continuation between *prev_state* and codepoint *cp*.

    Returns
    -------
    tuple[bool, int, int]
        ``(extends_previous, next_state, width_override)`` where
        ``width_override`` is ``-1`` (keep current cluster width), ``1``
        (narrow via ``VS15`` on an emoji variation base or first narrow glyph
        after ``Prepend``), or ``2`` (widen via ``VS16``, spacing continuation,
        emoji modifier, ZWJ pictographic, or Regional Indicator pair).
    """
    entry = ucd_lookup(cp)
    gcb = (entry >> 2) & 0x0F
    incb = (entry >> 6) & 0x03
    ep = bool(entry & EXT_PICT_BIT)
    w = entry & 0b11
    if w == 1 and ambiguous_width == 2 and (entry & EA_AMBIGUOUS_BIT):
        w = 2

    if prev_state & _ACTIVE_BIT:
        prev_g = (prev_state >> 1) & 0x0F
        ri_odd = (prev_state >> 5) & 0x01
        ep_state = (prev_state >> 6) & 0x03
        incb_state = (prev_state >> 8) & 0x03
        vs_base = (prev_state >> 10) & 0x01
        has_spacing = (prev_state >> 11) & 0x01
        multi_scalar = (prev_state >> 12) & 0x01

        if not mode_2027:
            if gcb == GCB_EXTEND:
                return (
                    True,
                    _pack_state(gcb, 0, ep_state, incb_state, 0, has_spacing, 1),
                    -1,
                )
            if w == 0:
                return False, CLUSTER_NONE, -1
            return False, init_cluster_state(cp, mode_2027=False), -1

        joined = False
        if prev_g == GCB_CR and gcb == GCB_LF:
            joined = True
        elif prev_g in (GCB_CR, GCB_LF, GCB_CONTROL) or gcb in (
            GCB_CR,
            GCB_LF,
            GCB_CONTROL,
        ):
            joined = False
        elif (
            (prev_g == GCB_L and gcb in (GCB_L, GCB_V, GCB_LV, GCB_LVT))
            or (prev_g in (GCB_LV, GCB_V) and gcb in (GCB_V, GCB_T))
            or (prev_g in (GCB_LVT, GCB_T) and gcb == GCB_T)
            or gcb in (GCB_EXTEND, GCB_ZWJ, GCB_SPACING_MARK)
            or prev_g == GCB_PREPEND
            or (incb_state == 2 and incb == INCB_CONSONANT)
            or (ep_state == 2 and ep)
            or (ri_odd == 1 and gcb == GCB_REGIONAL_INDICATOR)
        ):
            joined = True

        if joined:
            w_override = -1
            if cp == 0xFE0F and (vs_base or (vs16_always_wide and has_spacing)):
                w_override = 2
            elif cp == 0xFE0E and vs_base and vs15_narrows and not multi_scalar:
                w_override = 1
            elif not has_spacing and w >= 1:
                w_override = w
            elif has_spacing and (
                w >= 1
                or gcb == GCB_SPACING_MARK
                or ((entry & EMOJI_MOD_BIT) and ep_state == 1)
                or (ep_state == 2 and ep)
                or (ri_odd == 1 and gcb == GCB_REGIONAL_INDICATOR)
            ):
                w_override = 2

            next_ri = (ri_odd ^ 1) if gcb == GCB_REGIONAL_INDICATOR else 0
            if ep_state == 1 and gcb == GCB_EXTEND:
                next_ep = 1
            elif ep_state == 1 and gcb == GCB_ZWJ:
                next_ep = 2
            elif ep:
                next_ep = 1
            else:
                next_ep = 0

            if incb == INCB_CONSONANT:
                next_incb = 1
            elif incb_state in (1, 2) and incb == INCB_LINKER:
                next_incb = 2
            elif incb_state in (1, 2) and incb == INCB_EXTEND:
                next_incb = incb_state
            else:
                next_incb = 0

            next_vs = 1 if (entry & EMOJI_VS_BASE_BIT) else 0
            next_sp = 1 if (has_spacing or w >= 1 or gcb == GCB_SPACING_MARK) else 0
            next_multi = 0 if (not has_spacing and w >= 1) else 1
            return (
                True,
                _pack_state(
                    gcb,
                    next_ri,
                    next_ep,
                    next_incb,
                    next_vs,
                    next_sp,
                    next_multi,
                ),
                w_override,
            )

    if w == 0 and gcb in (
        GCB_CR,
        GCB_LF,
        GCB_CONTROL,
        GCB_EXTEND,
        GCB_ZWJ,
        GCB_SPACING_MARK,
        GCB_V,
        GCB_T,
    ):
        return False, CLUSTER_NONE, -1
    return False, init_cluster_state(cp, mode_2027=mode_2027), -1


def segment_graphemes(text: str) -> list[str]:
    """Segment *text* into Unicode 17.0.0 UAX #29 extended grapheme clusters."""
    if not text:
        return []
    clusters: list[str] = []
    buf: list[str] = [text[0]]
    state = init_cluster_state(ord(text[0]), mode_2027=True)
    for ch in text[1:]:
        cp = ord(ch)
        entry = ucd_lookup(cp)
        gcb = (entry >> 2) & 0x0F
        prev_g = (state >> 1) & 0x0F
        if prev_g in (GCB_CR, GCB_LF, GCB_CONTROL) and not (
            prev_g == GCB_CR and gcb == GCB_LF
        ):
            clusters.append("".join(buf))
            buf = [ch]
            state = init_cluster_state(cp, mode_2027=True)
            continue
        extends, next_state, _ = step_cluster(state, cp, mode_2027=True)
        if extends:
            buf.append(ch)
            state = next_state
        else:
            clusters.append("".join(buf))
            buf = [ch]
            state = init_cluster_state(cp, mode_2027=True)
    clusters.append("".join(buf))
    return clusters


def display_width(
    text: str,
    *,
    mode_2027: bool = True,
    profile: Profile | None = None,
) -> int:
    """Return rendered terminal column width of *text*.

    Parameters
    ----------
    text : str
        Unicode string to measure across extended grapheme clusters.
    mode_2027 : bool
        When ``True`` (default), apply DEC ``?2027`` UAX #29 clustering and
        emoji variation-selector width overrides.
    profile : Profile | None
        Optional :class:`~libvt.config.Profile` supplying
        :attr:`~libvt.config.Profile.unicode` width settings.

    Returns
    -------
    int
        Total occupied terminal columns.

    References
    ----------
    - `Unicode Standard Annex #11 — East Asian Width
      <https://www.unicode.org/reports/tr11/>`__
    - `Unicode Standard Annex #29 — Text Segmentation
      <https://www.unicode.org/reports/tr29/>`__
    - `ghostty-org/ghostty src/terminal/modes.zig (v1.4.0)
      <https://github.com/ghostty-org/ghostty/blob/v1.4.0/src/terminal/modes.zig#L403>`__

    Examples
    --------
    >>> from libvt._ucd import display_width
    >>> from libvt.config import Profile, UnicodeBehavior
    >>> display_width("日本")
    4
    >>> cjk = Profile(unicode=UnicodeBehavior(ambiguous_width=2))
    >>> display_width("αβ", profile=cjk)
    4
    """
    if text.isascii():
        return sum(1 for ch in text if " " <= ch <= "~")
    ambig_w = profile.unicode.ambiguous_width if profile is not None else 1
    vs15_narrows = (
        profile.unicode.vs15_narrows_wide_emoji if profile is not None else True
    )
    vs16_wide = profile.unicode.vs16_always_wide if profile is not None else False
    total = 0
    cur_w = 0
    state = CLUSTER_NONE
    for ch in text:
        cp = ord(ch)
        if 0x20 <= cp <= 0x7E and state == CLUSTER_NONE:
            cur_w = 1
            state = init_cluster_state(cp, mode_2027=mode_2027)
            continue
        extends, state, w_override = step_cluster(
            state,
            cp,
            mode_2027=mode_2027,
            vs15_narrows=vs15_narrows,
            vs16_always_wide=vs16_wide,
            ambiguous_width=ambig_w,
        )
        if extends:
            if w_override != -1:
                cur_w = w_override
        else:
            total += cur_w
            entry = ucd_lookup(cp)
            w = entry & 0b11
            cur_w = 2 if (w == 1 and ambig_w == 2 and (entry & EA_AMBIGUOUS_BIT)) else w
    return total + cur_w


def sanitize_terminal_text(text: str) -> str:
    """Escape C0, C1, ``DEL``, and BiDi override codepoints for safe display."""
    out: list[str] = []
    for ch in text:
        cp = ord(ch)
        if 0x20 <= cp <= 0x7E:
            out.append(ch)
        elif cp < 0x20 or 0x7F <= cp <= 0x9F or (ucd_lookup(cp) & BIDI_SPOOF_BIT):
            out.append(f"\\x{cp:02x}" if cp <= 0xFF else f"\\u{cp:04x}")
        else:
            out.append(ch)
    return "".join(out)


__all__ = [
    "BIDI_SPOOF_BIT",
    "CLUSTER_NONE",
    "EA_AMBIGUOUS_BIT",
    "EXPANDED_UCD_SHA256",
    "SAFE_NARROW_BMP_RE",
    "UNICODE_VERSION",
    "WidthRole",
    "char_width",
    "display_width",
    "init_cluster_state",
    "sanitize_terminal_text",
    "segment_graphemes",
    "step_cluster",
    "ucd_lookup",
]
