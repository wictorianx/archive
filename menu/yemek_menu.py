import json
import matplotlib.pyplot as plt
import numpy as np
import openpyxl
import pandas as pd

FILE_PATH = "YEMEK MENÜSÜ.xlsx"
SHEETS = ["23-29 Kasım 2026", "30.11.2026", "01-06 Aralık 2026"]

MEAL_LAYOUT = [
    ("1. Kahvaltı", range(7, 12), "Standart"),
    ("2. Meyve", [14], "Standart"),
    ("3. Öğle", range(15, 18), "Standart"),
    ("3. Öğle (Vej)", [18], "Vejetaryen"),
    ("4. İkindi", [21], "Standart"),
    ("5. Akşam", range(22, 27), "Standart"),
    ("6. Etüt", range(28, 30), "Standart"),
]


def parse_cal(val) -> float:
    if val is None or (isinstance(val, float) and np.isnan(val)):
        return 0.0
    if isinstance(val, (int, float)):
        return float(val)
    cleaned = str(val).lower().replace("kcal", "").replace(",", ".").strip()
    try:
        return float(cleaned)
    except ValueError:
        return 0.0


def load_items_and_days(file_path: str, sheet_names: list[str]) -> tuple[pd.DataFrame, pd.DataFrame, list[dict]]:
    wb_val = openpyxl.load_workbook(file_path, data_only=True)
    wb_raw = openpyxl.load_workbook(file_path, data_only=False)

    items = []
    days = []
    anomalies = []

    for sname in sheet_names:
        ws = wb_val[sname]
        ws_f = wb_raw[sname]

        for c in range(1, ws.max_column + 1):
            d_val = ws.cell(4, c).value
            n_val = ws.cell(5, c).value
            if d_val is None and n_val is None:
                continue

            fc, cc = c, c + 1
            d_str = str(d_val)[:10] if d_val else ""
            day_name = str(n_val).strip() if n_val else ""
            day_lbl = f"{day_name} ({d_str[5:]})" if d_str else day_name

            day_item_count = 0
            for m_label, rows, m_type in MEAL_LAYOUT:
                for r in rows:
                    raw_food = ws.cell(r, fc).value
                    raw_cal = ws.cell(r, cc).value
                    cal_num = parse_cal(raw_cal)

                    # Kalori var ama yemek adı boşsa
                    if (raw_food is None or str(raw_food).strip() == "") and cal_num > 0:
                        anomalies.append({
                            "Sekme": sname, "Gün": day_lbl, "Hücre": f"{openpyxl.utils.get_column_letter(fc)}{r}",
                            "Tip": "Boş yemek adı + pozitif kalori", "Detay": f"{cal_num} kcal"
                        })

                    # Özel gün / Açık büfe notu
                    if raw_food is not None and str(raw_food).strip() != "":
                        food_str = str(raw_food).strip()
                        if cal_num == 0 and food_str.isupper():
                            anomalies.append({
                                "Sekme": sname, "Gün": day_lbl, "Hücre": f"{openpyxl.utils.get_column_letter(fc)}{r}",
                                "Tip": "Özel gün / Açık büfe notu (0 kcal)", "Detay": food_str
                            })

                        # Olağandışı tek kalem kalorisi (ör. süt 420 kcal)
                        if "süt" in food_str.lower() and cal_num > 200:
                            anomalies.append({
                                "Sekme": sname, "Gün": day_lbl, "Hücre": f"{openpyxl.utils.get_column_letter(cc)}{r}",
                                "Tip": "Şüpheli yüksek kalori değeri", "Detay": f"{food_str}: {cal_num} kcal"
                            })

                        day_item_count += 1
                        items.append({
                            "Sekme": sname,
                            "Tarih": d_str,
                            "Gün": day_lbl,
                            "Öğün": m_label,
                            "Tip": m_type,
                            "Yemek": food_str,
                            "Kalori": cal_num,
                            "Ham_Kalori": repr(raw_cal),
                        })

            if day_item_count == 0:
                anomalies.append({
                    "Sekme": sname, "Gün": day_lbl, "Hücre": f"{openpyxl.utils.get_column_letter(fc)}6:30",
                    "Tip": "Gün menüsü tamamen boş", "Detay": "Hiç yemek kalemi yok"
                })

            bf = sum(parse_cal(ws.cell(r, cc).value) for r in range(7, 12))
            fr = parse_cal(ws.cell(14, cc).value)
            ln_std = sum(parse_cal(ws.cell(r, cc).value) for r in range(15, 18))
            ln_veg = parse_cal(ws.cell(18, cc).value)
            sn = parse_cal(ws.cell(21, cc).value)
            dn = sum(parse_cal(ws.cell(r, cc).value) for r in range(22, 27))
            et = sum(parse_cal(ws.cell(r, cc).value) for r in range(28, 30))

            actual_tot = bf + fr + ln_std + sn + dn + et
            sheet_tot = parse_cal(ws.cell(31, cc).value)
            formula_r31 = ws_f.cell(31, cc).value

            if abs(actual_tot - sheet_tot) > 1e-6:
                anomalies.append({
                    "Sekme": sname, "Gün": day_lbl, "Hücre": f"{openpyxl.utils.get_column_letter(cc)}31",
                    "Tip": "Toplam uyuşmazlığı (Gerçek vs Satır 31)",
                    "Detay": f"Gerçek={actual_tot:.0f}, Tablo={sheet_tot:.0f}, Formül={formula_r31}"
                })

            days.append({
                "Sekme": sname,
                "Tarih": d_str,
                "Gün": day_lbl,
                "Kahvaltı": bf,
                "Meyve": fr,
                "Öğle (Std)": ln_std,
                "Öğle (Vej)": ln_veg,
                "İkindi": sn,
                "Akşam": dn,
                "Etüt": et,
                "Gerçek Toplam": actual_tot,
                "Tablo Toplamı": sheet_tot,
                "Fark": actual_tot - sheet_tot,
            })

    return pd.DataFrame(items), pd.DataFrame(days), anomalies


def run_extensive_analysis(df_items: pd.DataFrame, df_days: pd.DataFrame, anomalies: list[dict]) -> dict:
    std_items = df_items[df_items["Tip"] == "Standart"]

    meal_stats = (
        std_items.groupby("Öğün")["Kalori"]
        .agg(adet="count", ortalama="mean", medyan="median", min="min", max="max", std="std")
        .round(1)
    )

    top_items = std_items.sort_values("Kalori", ascending=False).head(12)[
        ["Gün", "Öğün", "Yemek", "Kalori"]
    ]

    frequent_items = (
        std_items.groupby("Yemek")["Kalori"]
        .agg(tekrar="count", ort_kalori="mean")
        .query("tekrar >= 2")
        .sort_values(["tekrar", "ort_kalori"], ascending=[False, False])
        .round(1)
    )

    # Hamur işi / tatlı / paketli atıştırmalık taraması
    keywords = ["börek", "açma", "gözleme", "simit", "pankek", "poğaça", "kek", "pasta", "tart",
                "kurabiye", "çikolata", "bisküvi", "gofret", "hoşbeş", "canga", "gong", "crax", "kraker", "tatlı"]
    pattern = "|".join(keywords)
    sweet_pastry = std_items[std_items["Yemek"].str.lower().str.contains(pattern, regex=True)]
    sweet_pastry_by_day = (
        sweet_pastry.groupby("Gün")["Kalori"]
        .sum()
        .reindex(df_days["Gün"], fill_value=0.0)
    )

    return {
        "daily_summary": df_days["Gerçek Toplam"].describe().round(1).to_dict(),
        "meal_stats": meal_stats,
        "top_items": top_items,
        "frequent_items": frequent_items,
        "sweet_pastry_total_kcal": float(sweet_pastry["Kalori"].sum()),
        "sweet_pastry_share_pct": round(float(sweet_pastry["Kalori"].sum() / std_items["Kalori"].sum() * 100), 1),
        "sweet_pastry_by_day": sweet_pastry_by_day,
        "anomalies": pd.DataFrame(anomalies),
    }


def plot_full_dashboard(df_days: pd.DataFrame, results: dict, out_path: str = "menu_detayli_analiz.png") -> None:
    x = np.arange(len(df_days))
    labels = df_days["Gün"].tolist()

    fig, axes = plt.subplots(2, 2, figsize=(16, 10))
    ax1, ax2, ax3, ax4 = axes.flat

    # 1. Günlük öğün kırılımı
    bottom = np.zeros(len(df_days))
    for col, lbl, clr in [
        ("Kahvaltı", "Kahvaltı", "#4E79A7"),
        ("Meyve", "Meyve", "#76B7B2"),
        ("Öğle (Std)", "Öğle (Std)", "#59A14F"),
        ("İkindi", "İkindi", "#EDC948"),
        ("Akşam", "Akşam", "#E15759"),
        ("Etüt", "Etüt", "#B07AA1"),
    ]:
        arr = df_days[col].to_numpy()
        ax1.bar(x, arr, bottom=bottom, label=lbl, color=clr, width=0.6)
        bottom += arr
    ax1.set_title("1. Günlük Öğün Bazlı Kalori (kcal)")
    ax1.set_xticks(x)
    ax1.set_xticklabels(labels, rotation=30, ha="right", fontsize=8)
    ax1.legend(fontsize=7.5, ncol=2)
    ax1.grid(axis="y", linestyle=":", alpha=0.5)

    # 2. Gerçek toplam vs tablo toplamı farkı
    w = 0.36
    ax2.bar(x - w / 2, df_days["Gerçek Toplam"], width=w, label="Gerçek Toplam", color="#2B5C8F")
    ax2.bar(x + w / 2, df_days["Tablo Toplamı"], width=w, label="Tablo Satır 31", color="#F28E2B")
    ax2.set_title("2. Gerçek Toplam vs Dosyadaki Satır 31")
    ax2.set_xticks(x)
    ax2.set_xticklabels(labels, rotation=30, ha="right", fontsize=8)
    ax2.legend(fontsize=8)
    ax2.grid(axis="y", linestyle=":", alpha=0.5)

    # 3. Öğün başı kalori dağılımı (kutu grafiği)
    meal_order = ["1. Kahvaltı", "2. Meyve", "3. Öğle", "4. İkindi", "5. Akşam", "6. Etüt"]
    box_data = [
        df_days["Kahvaltı"].to_numpy(),
        df_days["Meyve"].to_numpy(),
        df_days["Öğle (Std)"].to_numpy(),
        df_days["İkindi"].to_numpy(),
        df_days["Akşam"].to_numpy(),
        df_days["Etüt"].to_numpy(),
    ]
    ax3.boxplot(box_data, patch_artist=True)
    ax3.set_title("3. Günlük Öğün Toplamlarının Dağılımı")
    ax3.set_xticks(np.arange(1, len(meal_order) + 1))
    ax3.set_xticklabels(meal_order, rotation=20, ha="right", fontsize=8.5)
    ax3.grid(axis="y", linestyle=":", alpha=0.5)

    # 4. Günlük hamur işi / tatlı / abur cubur kalorisi
    sp_vals = results["sweet_pastry_by_day"].to_numpy()
    ax4.bar(x, sp_vals, color="#D35400", width=0.55)
    ax4.set_title(f"4. Hamur İşi / Tatlı / Paketli Atıştırmalık (Pay: %{results['sweet_pastry_share_pct']})")
    ax4.set_xticks(x)
    ax4.set_xticklabels(labels, rotation=30, ha="right", fontsize=8)
    ax4.grid(axis="y", linestyle=":", alpha=0.5)

    plt.tight_layout()
    plt.savefig(out_path, dpi=150)
    plt.close()


if __name__ == "__main__":
    df_items, df_days, anomalies = load_items_and_days(FILE_PATH, SHEETS)
    res = run_extensive_analysis(df_items, df_days, anomalies)

    print("=== GÜNLÜK GERÇEK KALORİ ÖZETİ ===")
    print(res["daily_summary"])

    print("\n=== ÖĞÜN BAZLI KALEM İSTATİSTİKLERİ (STANDART) ===")
    print(res["meal_stats"])

    print("\n=== EN YÜKSEK KALORİLİ 12 KALEM ===")
    print(res["top_items"].to_string(index=False))

    print("\n=== EN ÇOK TEKRAR EDEN KALEMLER ===")
    print(res["frequent_items"].head(12))

    print(f"\n=== HAMUR İŞİ / TATLI / PAKETLİ ATIŞTIRMALIK PAYI: %{res['sweet_pastry_share_pct']} ({res['sweet_pastry_total_kcal']:.0f} kcal) ===")

    print("\n=== TESPİT EDİLEN ANOMALİ VE TUTARSIZLIKLAR ===")
    print(res["anomalies"].to_string(index=False))

    plot_full_dashboard(df_days, res)
    df_items.to_csv("menu_kalemleri_temiz.csv", index=False)
    df_days.to_csv("menu_gunluk_ozet.csv", index=False)
    with open("menu_anomali_raporu.json", "w", encoding="utf-8") as f:
        json.dump(anomalies, f, ensure_ascii=False, indent=2)
