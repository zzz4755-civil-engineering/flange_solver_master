"""
刚性法兰盘构件验算计算书 - 导出 Word 文档

依赖：python-docx
"""

import io
import os
from typing import Any, Dict, Optional

try:
    from docx import Document as DocxDocument
    from docx.shared import Pt, Inches, RGBColor
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml.ns import qn
    HAS_DOCX = True
except ImportError:
    HAS_DOCX = False
    DocxDocument = None
    Inches = None
    RGBColor = None


# 正文：汉字用宋体，数字/字母/符号用新罗马（Times New Roman）
FONT_EAST_ASIA_BODY = "宋体"
FONT_ASCII = "Times New Roman"


def _set_run_heiti(run):
    """标题 run：汉字黑体，数字/字母/符号新罗马。"""
    try:
        run.font.name = FONT_ASCII
        run._element.rPr.rFonts.set(qn("w:eastAsia"), "黑体")
    except Exception:
        pass


def _add_heading_heiti(doc, text: str, level: int = 1):
    """添加标题并设为黑体。"""
    p = doc.add_heading(text, level=level)
    for run in p.runs:
        _set_run_heiti(run)
    return p


def _add_paragraph(doc, text: str, bold: bool = False, font_size: Optional[float] = None):
    """正文：汉字宋体，数字/字母/符号新罗马。"""
    p = doc.add_paragraph()
    run = p.add_run(text)
    run.bold = bold
    if font_size is not None:
        run.font.size = Pt(font_size)
    try:
        run.font.name = FONT_ASCII
        run._element.rPr.rFonts.set(qn("w:eastAsia"), FONT_EAST_ASIA_BODY)
    except Exception:
        pass
    return p


def _add_paragraph_conclusion(doc, text: str, is_ok: bool):
    """结论段落：通过标绿，不通过标红。"""
    p = doc.add_paragraph()
    run = p.add_run(text)
    run.bold = True
    try:
        run.font.name = FONT_ASCII
        run._element.rPr.rFonts.set(qn("w:eastAsia"), FONT_EAST_ASIA_BODY)
        if RGBColor is not None:
            run.font.color.rgb = RGBColor(0, 128, 0) if is_ok else RGBColor(255, 0, 0)
    except Exception:
        pass
    return p


def _design_code_short(name: str) -> str:
    """规范全称 -> 简称（用于计算书标题）。"""
    if not name:
        return "高耸规"
    if "高耸" in name:
        return "高耸规"
    if "架空" in name or "杆塔" in name:
        return "杆塔规"
    return name[:3] + "规" if len(name) >= 3 else name


def _fmt(v: Any, decimals: int = 2, scientific: bool = False) -> str:
    """格式化数值用于计算书显示。"""
    if v is None:
        return "—"
    try:
        if scientific and abs(v) >= 1e4:
            return f"{v:.2e}"
        if isinstance(v, float):
            return f"{v:.{decimals}f}".rstrip("0").rstrip(".")
        return str(v)
    except Exception:
        return str(v)


def generate_calculation_report(context: Dict[str, Any], output_path: str) -> str:
    """
    根据验算上下文生成构件验算计算书 Word 文档。

    Args:
        context: 包含设计条件、最优方案、验算结果、重量与几何的字典
        output_path: 输出 .docx 文件路径

    Returns:
        实际保存的绝对路径；若未安装 python-docx 或出错则返回空字符串。
    """
    if not HAS_DOCX:
        return ""

    try:
        doc = DocxDocument()
        # 标题（黑体）
        title = _add_heading_heiti(doc, "刚性法兰盘构件验算计算书", level=0)
        title.alignment = WD_ALIGN_PARAGRAPH.CENTER

        # 1. 设计条件
        _add_heading_heiti(doc, "1. 设计条件", level=1)
        dc = context.get("design_condition", {})
        _add_paragraph(doc, f"计算规范：{dc.get('design_code', '高耸结构设计标准GB50135-2019')}")
        _add_paragraph(doc, f"设计弯矩 M = {dc.get('M', 0):.2e} N·mm")
        _add_paragraph(doc, f"设计轴力 N = {dc.get('N', 0):.2e} N")
        _add_paragraph(doc, f"管径 D = {dc.get('D', 0):.0f} mm")
        _add_paragraph(doc, f"螺栓种类与等级：{dc.get('bolt_category', '')} - {dc.get('bolt_grade', '')}")
        _add_paragraph(doc, f"钢材牌号：{dc.get('steel_grade', '')}")
        _add_paragraph(doc, f"应力比限值：{dc.get('utilization_limit', 1.0):.2f}")
        _add_paragraph(doc, f"设计模式：{dc.get('design_mode', '')}")

        # 2. 最优设计方案
        _add_heading_heiti(doc, "2. 最优设计方案", level=1)
        bd = context.get("best_design", {})
        _add_paragraph(doc, f"螺栓数量 n = {bd.get('n', 0)} 个")
        _add_paragraph(doc, f"螺栓直径 d = {bd.get('d', 0):.0f} mm (M{bd.get('d', 0):.0f})")
        _add_paragraph(doc, f"法兰盘外径 R = {bd.get('R', 0)} mm")
        _add_paragraph(doc, f"螺栓圆半径 R1 = {bd.get('R1', 0)} mm")
        t_flange = bd.get("t_flange")
        _add_paragraph(doc, f"法兰盘厚度 t_flange = {t_flange} mm" if t_flange is not None else "法兰盘厚度 t_flange = N/A")
        _add_paragraph(doc, f"加劲肋高度 h = {bd.get('h', 0):.1f} mm")
        _add_paragraph(doc, f"加劲肋厚度 t = {bd.get('t', 0)} mm")

        # 3. 验算结果（含公式与代入过程）
        _add_heading_heiti(doc, "3. 验算结果", level=1)
        ver = context.get("verification", {})
        dc = context.get("design_condition", {})
        bd = context.get("best_design", {})
        geo = context.get("geometry", {})
        code_short = _design_code_short(dc.get("design_code", "高耸结构设计标准GB50135-2019"))

        # 3.1 螺栓承载力（规范号由验算引擎返回：高耸规5.9.2-1 或 杆塔规7.3.1-2）
        bolt = ver.get("bolt", {})
        bolt_formula_ref = bolt.get("formula_ref") or f"{code_short}5.9.2-1"
        _add_heading_heiti(doc, f"3.1 螺栓承载力（{bolt_formula_ref}）", level=2)
        M = dc.get("M", 0)
        N = dc.get("N", 0)
        n = bd.get("n", 0)
        R1 = bd.get("R1", 0)
        # 杆塔规时写出大/小偏心判断的代数计算过程，并注明结论
        if bolt_formula_ref.startswith("杆塔规"):
            r2 = bolt.get("ecc_r2")
            m_div_n = bolt.get("ecc_M_div_N_mm")
            thresh = bolt.get("ecc_threshold_08r2")
            axis_at_08r2 = bolt.get("axis_at_08r2")
            D = dc.get("D", 0)
            N_val = dc.get("N", 0)
            M_val = dc.get("M", 0)
            _add_paragraph(doc, "偏心判断（杆塔规 7.3.1）：当 M/|N| ≥ 0.8r_2 时为大偏心，旋转轴取距管心 0.8r_2；否则为小偏心，旋转轴取管心。")
            if r2 is not None and thresh is not None:
                _add_paragraph(doc, f"      r_2 = D/2 = {_fmt(D)}/2 = {_fmt(r2)} mm，0.8r_2 = 0.8 × {_fmt(r2)} = {_fmt(thresh)} mm")
            if m_div_n is not None and M_val and N_val is not None:
                _add_paragraph(doc, f"      M/|N| = {_fmt(M_val, 0, True)} / |{_fmt(N_val, 0, True)}| = {_fmt(m_div_n)} mm")
            if thresh is not None and m_div_n is not None:
                if axis_at_08r2:
                    _add_paragraph(doc, f"      因 M/|N| = {_fmt(m_div_n)} ≥ 0.8r_2 = {_fmt(thresh)}，故为大偏心。")
                else:
                    _add_paragraph(doc, f"      因 M/|N| = {_fmt(m_div_n)} < 0.8r_2 = {_fmt(thresh)}，故为小偏心。")
            else:
                ecc_type = "大偏心" if axis_at_08r2 else "小偏心"
                _add_paragraph(doc, f"      计算情况：{ecc_type}。")
            _add_paragraph(doc, "      计算取螺栓：远离旋转轴一侧（Y₁ 为距旋转轴最远，该螺栓拉力最大，按 N_max^b 验算）。")
        _add_paragraph(doc, "验算条件：N_max^b ≤ N_f^b")
        _add_paragraph(doc, "（1）单个螺栓最大拉力：N_max^b = (M × y_n) / (Σ y_i²) + N / n（杆塔规为 Y_1/ΣY_i²，原理一致）")
        y_n = bolt.get("y_n")
        sum_y2 = bolt.get("sum_y_squared")
        Nb = bolt.get("N_bending")
        Na = bolt.get("N_axial")
        if y_n is not None and sum_y2 is not None and Nb is not None and Na is not None:
            _add_paragraph(doc, f"      M = {_fmt(M, 0, True)} N·mm，N = {_fmt(N, 0, True)} N，n = {n}，R1 = {_fmt(R1)} mm")
            _add_paragraph(doc, f"      y_n = {_fmt(y_n)} mm，Σ y_i² = {_fmt(sum_y2)} mm²")
            _add_paragraph(doc, f"      弯矩引起：(M×y_n)/(Σy_i²) = {_fmt(Nb, 2)} N；轴力引起：N/n = {_fmt(Na, 2)} N")
            _add_paragraph(doc, f"      代入得 N_max^b = {_fmt(Nb)} + {_fmt(Na)} = {bolt.get('N_max_b', 0):.2f} N = {bolt.get('N_max_b', 0) / 1000:.2f} kN")
        _add_paragraph(doc, "（2）单个螺栓抗拉承载力设计值：N_f^b = f_tb × A_s（按螺栓表内规格对应有效直径与 A_s 验算，非随机数）")
        d_std_bolt = bolt.get("bolt_diameter_standard")
        if d_std_bolt is not None:
            _add_paragraph(doc, f"      螺栓表内规格：M{_fmt(d_std_bolt, 0)}（对应有效直径 d₃ 与应力截面积 A_s）")
        f_tb = bolt.get("f_tb")
        A_s = bolt.get("A_s")
        if f_tb is not None and A_s is not None:
            _add_paragraph(doc, f"      f_tb = {_fmt(f_tb)} MPa，A_s = {_fmt(A_s)} mm²")
            _add_paragraph(doc, f"      代入得 N_f^b = {_fmt(f_tb)} × {_fmt(A_s)} = {bolt.get('N_f_b', 0):.2f} N = {bolt.get('N_f_b', 0) / 1000:.2f} kN")
        _add_paragraph(doc, f"应力比 = N_max^b / N_f^b = {bolt.get('utilization', 0):.3f}（限值 {bolt.get('utilization_limit', 1.0):.2f}）")
        _add_paragraph_conclusion(doc, f"结论：{'通过' if bolt.get('ok') else '不通过'}", bolt.get('ok', False))

        # 3.2 法兰板抗弯（高耸规 5.9.2-2～4 或 杆塔规 7.3.1-3～5）
        flange = ver.get("flange", {})
        flange_formula_ref = flange.get("formula_ref") or (f"{code_short}5.9.2-2～4" if code_short != "杆塔规" else "杆塔规7.3.1-3～5")
        _add_heading_heiti(doc, f"3.2 法兰板抗弯（{flange_formula_ref}）", level=2)
        if not flange.get("skipped"):
            if flange.get("formula_ref") == "杆塔规7.3.1-3～5" or (code_short == "杆塔规" and flange.get("Lx") is not None):
                _add_paragraph(doc, "验算条件：t_f ≥ √(5×M_max/(f_y/γ_R))，γ_R 按法兰板厚度与钢号查表 4.4.1-2。")
                _add_paragraph(doc, "（1）几何：Lx = 2×sin(π/n)×R1（环向），Ly = min(1.8×Ly1, 2.2×Ly2)（径向），Ly1 = R1−D/2，Ly2 = R−R1。")
                Lx, Ly = flange.get("Lx"), flange.get("Ly")
                ly_lx = flange.get("ly_over_lx")
                beta = flange.get("beta")
                if Lx is not None and Ly is not None:
                    _add_paragraph(doc, f"      Lx = {_fmt(Lx)} mm，Ly = {_fmt(Ly)} mm，Ly/Lx = {_fmt(ly_lx)}，β = {_fmt(beta)}（表 7.3.1）")
                if flange.get("ly_lx_below_035"):
                    _add_paragraph(doc, "      提示：Ly/Lx < 0.35，按表 7.3.1 中 0.35 对应值计算。")
                _add_paragraph(doc, "（2）均布荷载与弯矩：q = N_b_nmax/(Lx×Ly)，M_max = β×q×Lx²")
                N_tmax = flange.get("N_tmax")
                q = flange.get("q")
                Mmax = flange.get("Mmax")
                if N_tmax is not None and q is not None:
                    _add_paragraph(doc, f"      N_b_nmax = {_fmt(N_tmax)} N，q = {_fmt(q)} N/mm²，M_max = {_fmt(Mmax)} N·mm/mm")
                _add_paragraph(doc, "（3）所需厚度：t_required = √(5×M_max/(f_y/γ_R))，γ_R 按法兰板厚度查表 4.4.1-2")
                f_y = flange.get("f_y")
                gamma_R = flange.get("gamma_R")
                t_req = flange.get("t_required")
                t_f = flange.get("t_flange")
                if f_y is not None and gamma_R is not None:
                    _add_paragraph(doc, f"      f_y = {_fmt(f_y)} MPa，γ_R = {_fmt(gamma_R)}，t_required = {_fmt(t_req)} mm，t_flange = {_fmt(t_f)} mm")
            else:
                _add_paragraph(doc, "验算条件：t_flange ≥ t_required，t_required = √(5 × Mmax / f_eff)")
                _add_paragraph(doc, "其中 f_eff = f × 应力比限值（钢材抗拉设计值按法兰板厚度取厚度修正）；Mmax 按单位板宽均布荷载计算。")
                _add_paragraph(doc, "（1）几何与弯矩系数：b1 = 2π×R1/n，b2 = 2π×R/n，b = (b1+b2)/2，a/b 查表得 m_b")
                a, b1, b2, b = flange.get("a"), flange.get("b1"), flange.get("b2"), flange.get("b")
                aob = flange.get("a_over_b")
                m_b = flange.get("m_b")
                if b1 is not None and b2 is not None and b is not None:
                    _add_paragraph(doc, f"      b1 = {_fmt(b1)} mm，b2 = {_fmt(b2)} mm，b = (b1+b2)/2 = {_fmt(b)} mm")
                if a is not None and aob is not None and m_b is not None:
                    _add_paragraph(doc, f"      a = {_fmt(a)} mm，a/b = {_fmt(aob)}，m_b = {_fmt(m_b)}")
                if flange.get("a_over_b_below_035"):
                    _add_paragraph(doc, "      提示：a/b < 0.35，按表 5.9.2 中 0.35 对应值计算。")
                _add_paragraph(doc, "（2）单位宽度线荷载与弯矩：q = N_tmax/(b×a)，Mmax = m_b × q × b²")
                N_tmax = flange.get("N_tmax")
                q = flange.get("q")
                Mmax = flange.get("Mmax")
                if N_tmax is not None and q is not None and b is not None:
                    _add_paragraph(doc, f"      N_tmax = {_fmt(N_tmax)} N，q = N_tmax/(b×a) = {_fmt(q)} N/mm²")
                if Mmax is not None:
                    _add_paragraph(doc, f"      Mmax = m_b × q × b² = {_fmt(Mmax)} N·mm/mm")
                _add_paragraph(doc, "（3）所需厚度与有效强度：t_required = √(5×Mmax/f_eff)，f_eff = f × 应力比限值")
                f = flange.get("f")
                u_limit = flange.get("utilization_limit")
                f_eff = flange.get("f_eff")
                t_req = flange.get("t_required")
                t_f = flange.get("t_flange")
                if f is not None and u_limit is not None and f_eff is not None:
                    _add_paragraph(doc, f"      f = {_fmt(f)} MPa（按厚度 t_flange 查材料库），应力比限值 = {_fmt(u_limit)}，f_eff = f×限值 = {_fmt(f_eff)} MPa")
            if t_req is not None:
                if flange.get("formula_ref") == "杆塔规7.3.1-3～5":
                    _add_paragraph(doc, f"      t_required = √(5×M_max/(f_y/γ_R)) = {_fmt(t_req)} mm")
                else:
                    _add_paragraph(doc, f"      t_required = √(5×Mmax/f_eff) = {_fmt(t_req)} mm")
            _add_paragraph(doc, f"      t_flange = {t_f} mm")
            _add_paragraph(doc, f"应力比 = 5×Mmax/(f×t_flange²) = {flange.get('utilization_flange', 0):.3f}")
            _add_paragraph_conclusion(doc, f"结论：{'通过' if flange.get('ok') else '不通过'}", flange.get('ok', False))
        else:
            _add_paragraph(doc, "（本项未计算）")

        # 3.3 加劲板（杆塔规：板材强度 7.3.1-6～8 + 焊缝；高耸规：焊缝 5.9.2-5～8）
        stiff = ver.get("stiffener", {})
        sect_33_title = f"3.3 加劲板验算（杆塔规7.3.1-6～8及焊缝）" if code_short == "杆塔规" else f"3.3 加劲板焊缝（{code_short}5.9.2-5～8）"
        _add_heading_heiti(doc, sect_33_title, level=2)
        if not stiff.get("skipped"):
            if code_short == "杆塔规" and stiff.get("sigma_side") is not None:
                _add_paragraph(doc, "杆塔规 7.3.1-6～8 加劲板板材强度：侧面正应力 σ ≤ f_y/γ_R，侧面剪应力 τ ≤ f_v，底面正应力 σ ≤ f_y/γ_R；γ_R 按加劲板厚度与钢号查表 4.4.1-2。")
                dr = stiff.get("design_resistance")
                f_v = stiff.get("f_v")
                _add_paragraph(doc, f"      侧面正应力 σ = 6αN_b_tmax·e/(t_s·(h_s-S)²) = {stiff.get('sigma_side', 0):.2f} MPa（限值 f_y/γ_R = {dr:.2f} MPa）")
                _add_paragraph(doc, f"      侧面剪应力 τ = αN_b_tmax/(h_s·t_s) = {stiff.get('tau_side', 0):.2f} MPa（限值 f_v = {f_v:.2f} MPa）")
                _add_paragraph(doc, f"      底面正应力 σ = {stiff.get('sigma_bottom', 0):.2f} MPa（限值 f_y/γ_R = {dr:.2f} MPa）")
                _add_paragraph_conclusion(doc, f"板材强度：{'通过' if stiff.get('plate_ok', False) else '不通过'}", stiff.get("plate_ok", False))
            _add_paragraph(doc, "焊缝验算（与高耸规一致）：竖向焊缝 τ_I、σ_f、√(σ_f²+3τ_I²) ≤ 1.1×f_eff；水平焊缝 σ_I ≤ f_eff；f_eff = f_w × 应力比限值。")
            _add_paragraph(doc, "（1）等效荷载与有效尺寸：F = α×N_tmax；h_eff = h - S - 2t，B_eff = B - S - 2t（S 为加劲板切角，默认 20 mm）")
            alpha = stiff.get("alpha")
            N_tmax_s = stiff.get("N_tmax")
            F = stiff.get("F")
            S_val = stiff.get("S") or stiff.get("S1")
            h_eff = stiff.get("h_eff")
            B_eff = stiff.get("B_eff")
            if alpha is not None and N_tmax_s is not None and F is not None:
                _add_paragraph(doc, f"      α = {_fmt(alpha)}（按 a/b 查表），N_tmax = {_fmt(N_tmax_s)} N，F = α×N_tmax = {_fmt(F)} N")
            if code_short == "杆塔规" and stiff.get("ly_lx_below_035"):
                _add_paragraph(doc, "      提示：Ly/Lx < 0.35，按表 7.3.1 中 0.35 对应值计算。")
            if code_short != "杆塔规" and stiff.get("a_over_b_below_035"):
                _add_paragraph(doc, "      提示：a/b < 0.35，按表 5.9.2 中 0.35 对应值计算。")
            if S_val is not None and h_eff is not None and B_eff is not None:
                _add_paragraph(doc, f"      S = {_fmt(S_val)} mm，h_eff = {_fmt(h_eff)} mm，B_eff = {_fmt(B_eff)} mm")
            _add_paragraph(doc, "（2）竖向焊缝：τ_I = F/(t×h_eff)，σ_f = 6×F×e/(t×h_eff²)，组合应力 = √(σ_f²+3τ_I²)")
            f_w = stiff.get("f_w")
            f_eff = stiff.get("f_eff")
            u_limit = stiff.get("utilization_limit")
            if f_w is not None and f_eff is not None and u_limit is not None:
                _add_paragraph(doc, f"      f_w = {_fmt(f_w)} MPa，应力比限值 = {_fmt(u_limit)}，f_eff = f_w×限值 = {_fmt(f_eff)} MPa")
            _add_paragraph(doc, f"      τ_I = {stiff.get('tau_I', 0):.2f} MPa，σ_f = {stiff.get('sigma_f', 0):.2f} MPa，√(σ_f²+3τ_I²) = {stiff.get('sigma_eq', 0):.2f} MPa（限值 1.1×f_eff = {1.1 * stiff.get('f_eff', 0):.2f} MPa）")
            _add_paragraph(doc, "（3）水平焊缝：σ_I = F/(t×B_eff)")
            _add_paragraph(doc, f"      σ_I = {stiff.get('sigma_I', 0):.2f} MPa（限值 f_eff = {stiff.get('f_eff', 0):.2f} MPa）")
            u_weld = stiff.get("utilization_weld")
            if u_weld is not None:
                _add_paragraph(doc, f"焊缝应力比 = max(各应力/f_w) = {u_weld:.3f}（限值 {stiff.get('utilization_limit', 0):.2f}）")
            _add_paragraph_conclusion(doc, f"结论：{'通过' if stiff.get('ok', stiff.get('is_ok', False)) else '不通过'}", stiff.get("ok", stiff.get("is_ok", False)))
        else:
            _add_paragraph(doc, "（本项未计算）")

        # 验算总结（通过标绿，不通过标红）
        all_ok = context.get("verification_all_ok", False)
        _add_paragraph_conclusion(
            doc,
            "验算总结：" + ("所有验算项均通过，该方案满足强度要求。" if all_ok else "上述验算中存在不通过项，该方案不满足强度要求。"),
            all_ok,
        )

        # 4. 重量与目标函数
        _add_heading_heiti(doc, "4. 重量与目标函数", level=1)
        wt = context.get("weight", {})
        W_val = wt.get("W", 0)
        W_ref_val = wt.get("W_ref", 0)
        w_util = wt.get("w_util", 0)
        w_weight = wt.get("w_weight", 0)
        w_center = wt.get("w_center", 0)
        util_term = wt.get("util_term")
        weight_term = wt.get("weight_term")
        center_term = wt.get("center_term")
        center_value = wt.get("center_value")
        O_val = wt.get("O", 0)

        _add_paragraph(doc, f"总重量 W = {W_val:.2f} kg")
        W_half = wt.get("W_half_bolts")
        if W_half is not None:
            _add_paragraph(doc, f"半数螺栓计列质量 W_half = {W_half:.2f} kg")
        _add_paragraph(doc, f"参考重量 W_ref = {W_ref_val:.1f} kg")
        _add_paragraph(doc, f"权重系数 w_util = {w_util}，w_weight = {w_weight}，w_center = {w_center}")
        _add_paragraph(doc, "目标函数 O = w_util×应力比项 + w_weight×重量项 + w_center×螺栓中置项（均为无量纲）：")
        if util_term is not None:
            _add_paragraph(doc, f"  应力比项 util_term = 平均((u-1)²) = {_fmt(util_term, 4)}")
        if weight_term is not None:
            _add_paragraph(doc, f"  重量项 weight_term = (W/W_ref)² = ({W_val:.2f}/{W_ref_val:.1f})² = {_fmt(weight_term, 4)}")
        if center_term is not None:
            _add_paragraph(doc, f"  螺栓中置项 center_term = ((R1-R1_ideal)/(R-D/2))² = {_fmt(center_term, 4)}" + (f"（R1_ideal = {_fmt(center_value)} mm）" if center_value is not None else ""))
        if util_term is not None and weight_term is not None and center_term is not None:
            _add_paragraph(doc, "各项加权贡献：")
            contrib_util = w_util * util_term
            contrib_weight = w_weight * weight_term
            contrib_center = w_center * center_term
            _add_paragraph(doc, f"  w_util×util_term = {w_util}×{_fmt(util_term, 4)} = {_fmt(contrib_util, 4)}")
            _add_paragraph(doc, f"  w_weight×weight_term = {w_weight}×{_fmt(weight_term, 4)} = {_fmt(contrib_weight, 4)}")
            _add_paragraph(doc, f"  w_center×center_term = {w_center}×{_fmt(center_term, 4)} = {_fmt(contrib_center, 4)}")
        _add_paragraph(doc, f"目标函数值 O = {_fmt(O_val, 4)}")

        # 5. 几何参数汇总
        _add_heading_heiti(doc, "5. 几何参数汇总", level=1)
        geo = context.get("geometry", {})
        _add_paragraph(doc, f"法兰盘外径 R = {geo.get('R', 0)} mm")
        _add_paragraph(doc, f"螺栓圆半径 R1 = {geo.get('R1', 0)} mm")
        _add_paragraph(doc, f"加劲板宽度 B = {geo.get('B', 0):.1f} mm")
        _add_paragraph(doc, f"偏心距 e = {geo.get('e', 0):.1f} mm")
        L_val = geo.get("L")
        _add_paragraph(doc, f"单根螺栓长度 L = {L_val} mm" if isinstance(L_val, (int, float)) else f"单根螺栓长度 L = {L_val}")
        _add_paragraph(doc, f"加劲肋厚度 t = {geo.get('t', 0)} mm")

        # 6. 收敛曲线（若有则嵌入，标题与所用算法一致）
        conv_bytes = context.get("convergence_image_bytes")
        if conv_bytes and Inches is not None:
            try:
                conv_heading = context.get("convergence_section_title", "6. GA 收敛曲线")
                _add_heading_heiti(doc, conv_heading, level=1)
                doc.add_picture(io.BytesIO(conv_bytes), width=Inches(5.0))
            except Exception:
                pass

        abs_path = os.path.abspath(output_path)
        os.makedirs(os.path.dirname(abs_path) or ".", exist_ok=True)
        doc.save(abs_path)
        return abs_path
    except Exception:
        return ""
