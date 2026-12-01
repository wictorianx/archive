import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import requests


def fetch_historical_runs(
    latitude: float = 41.0082,
    longitude: float = 28.9784,
    start_date: str = "2026-08-01",
    end_date: str = "2026-11-15",
    timezone: str = "Europe/Istanbul",
) -> pd.DataFrame:
  """Fetch real archived forecast runs (1d, 3d, 5d, 7d lead times) vs. realized weather."""
  url = "https://previous-runs-api.open-meteo.com/v1/forecast"
  params = {
      "latitude": latitude,
      "longitude": longitude,
      "start_date": start_date,
      "end_date": end_date,
      "hourly": [
          "temperature_2m",  # Day 0 (realized / best-estimate analysis)
          "temperature_2m_previous_day1",  # Forecast issued 1 day ahead
          "temperature_2m_previous_day3",  # Forecast issued 3 days ahead
          "temperature_2m_previous_day5",  # Forecast issued 5 days ahead
          "temperature_2m_previous_day7",  # Forecast issued 7 days ahead
          "precipitation",
          "precipitation_previous_day1",
          "precipitation_previous_day3",
      ],
      "timezone": timezone,
  }

  resp = requests.get(url, params=params, timeout=30)
  resp.raise_for_status()
  payload = resp.json()

  df = pd.DataFrame(payload["hourly"])
  df["time"] = pd.to_datetime(df["time"])
  df = df.rename(
      columns={
          "temperature_2m": "obs_temp",
          "temperature_2m_previous_day1": "fc_1d",
          "temperature_2m_previous_day3": "fc_3d",
          "temperature_2m_previous_day5": "fc_5d",
          "temperature_2m_previous_day7": "fc_7d",
          "precipitation": "obs_rain_mm",
          "precipitation_previous_day1": "fc_rain_1d",
          "precipitation_previous_day3": "fc_rain_3d",
      }
  )

  # Baselines for comparison
  df["persist_1d"] = df["obs_temp"].shift(24)
  df["persist_3d"] = df["obs_temp"].shift(72)
  return df.dropna(subset=["obs_temp"]).reset_index(drop=True)


def evaluate_horizons(df: pd.DataFrame) -> pd.DataFrame:
  """Score real historical temperature forecasts across lead times."""
  candidates = [
      ("1-Day Ahead Forecast", "fc_1d"),
      ("3-Day Ahead Forecast", "fc_3d"),
      ("5-Day Ahead Forecast", "fc_5d"),
      ("7-Day Ahead Forecast", "fc_7d"),
      ("1-Day Persistence", "persist_1d"),
      ("3-Day Persistence", "persist_3d"),
  ]

  rows = []
  for label, col in candidates:
    valid = df[["obs_temp", col]].dropna()
    err = valid[col] - valid["obs_temp"]
    mae = float(np.mean(np.abs(err)))
    rmse = float(np.sqrt(np.mean(err**2)))
    bias = float(np.mean(err))
    max_err = float(np.max(np.abs(err)))
    corr = float(np.corrcoef(valid["obs_temp"], valid[col])[0, 1])

    rows.append({
        "Model / Horizon": label,
        "Hours": len(valid),
        "MAE (°C)": round(mae, 3),
        "RMSE (°C)": round(rmse, 3),
        "Bias (°C)": round(bias, 3),
        "Max |Err| (°C)": round(max_err, 2),
        "Corr (r)": round(corr, 3),
    })

  return pd.DataFrame(rows)


def evaluate_rain_hits(df: pd.DataFrame, threshold_mm: float = 0.2) -> pd.DataFrame:
  """Evaluate wet-hour detection (Hit Rate, False Alarm Ratio, CSI) at 1d vs 3d."""
  rows = []
  for label, col in [("1-Day Rain Forecast", "fc_rain_1d"), ("3-Day Rain Forecast", "fc_rain_3d")]:
    valid = df[["obs_rain_mm", col]].dropna()
    obs_wet = valid["obs_rain_mm"] >= threshold_mm
    fc_wet = valid[col] >= threshold_mm

    hits = int((obs_wet & fc_wet).sum())
    misses = int((obs_wet & ~fc_wet).sum())
    false_alarms = int((~obs_wet & fc_wet).sum())

    pod = hits / (hits + misses) if (hits + misses) else 0.0  # Probability of Detection
    far = false_alarms / (hits + false_alarms) if (hits + false_alarms) else 0.0  # False Alarm Ratio
    csi = hits / (hits + misses + false_alarms) if (hits + misses + false_alarms) else 0.0

    rows.append({
        "Horizon": label,
        "Hits": hits,
        "Misses": misses,
        "False Alarms": false_alarms,
        "Hit Rate (POD)": round(pod, 3),
        "False Alarm Ratio": round(far, 3),
        "CSI": round(csi, 3),
    })
  return pd.DataFrame(rows)


def plot_real_verification(df: pd.DataFrame, out_path: str = "real_historical_forecasts.png") -> None:
  """Plot error growth by lead day, diurnal bias, and biggest forecast misses."""
  fig, axes = plt.subplots(3, 1, figsize=(12, 10), constrained_layout=True)

  # 1. Rolling 7-day MAE over the historical window
  for col, label in [("fc_1d", "1d Ahead"), ("fc_3d", "3d Ahead"), ("fc_7d", "7d Ahead")]:
    rolling_mae = (df[col] - df["obs_temp"]).abs().rolling(24 * 7).mean()
    axes[0].plot(df["time"], rolling_mae, label=label)
  axes[0].set_title("7-Day Rolling MAE Over Historical Period")
  axes[0].set_ylabel("MAE (°C)")
  axes[0].legend()
  axes[0].grid(alpha=0.3)

  # 2. Signed Bias by Hour of Day (checks if model overpredicts afternoon highs or night lows)
  hourly_bias = pd.DataFrame({
      "1d Bias": (df["fc_1d"] - df["obs_temp"]).groupby(df["time"].dt.hour).mean(),
      "3d Bias": (df["fc_3d"] - df["obs_temp"]).groupby(df["time"].dt.hour).mean(),
      "7d Bias": (df["fc_7d"] - df["obs_temp"]).groupby(df["time"].dt.hour).mean(),
  })
  hourly_bias.plot(ax=axes[1], marker="o", markersize=4)
  axes[1].axhline(0, color="black", linewidth=1, linestyle="--")
  axes[1].set_title("Mean Forecast Bias by Hour of Day (Forecast - Observed)")
  axes[1].set_xlabel("Hour of Day")
  axes[1].set_ylabel("Bias (°C)")
  axes[1].grid(alpha=0.3)

  # 3. Error distribution boxplot across lead times
  err_data = [
      (df["fc_1d"] - df["obs_temp"]).dropna(),
      (df["fc_3d"] - df["obs_temp"]).dropna(),
      (df["fc_5d"] - df["obs_temp"]).dropna(),
      (df["fc_7d"] - df["obs_temp"]).dropna(),
  ]
  axes[2].boxplot(err_data, tick_labels=["1d Ahead", "3d Ahead", "5d Ahead", "7d Ahead"], showfliers=False)
  axes[2].axhline(0, color="crimson", linestyle="--", linewidth=1)
  axes[2].set_title("Forecast Error Spread Across Lead Times (Outliers Hidden)")
  axes[2].set_ylabel("Error (°C)")
  axes[2].grid(axis="y", alpha=0.3)

  plt.savefig(out_path, dpi=150)
  print(f"\nSaved plot to {out_path}")


if __name__ == "__main__":
  # Default coordinates: Istanbul (41.0082, 28.9784) — change to any city/lat/lon
  df = fetch_historical_runs(
      latitude=41.0082,
      longitude=28.9784,
      start_date="2026-08-01",
      end_date="2026-11-15",
  )

  print("=== REAL HISTORICAL TEMPERATURE FORECAST VERIFICATION ===")
  print(evaluate_horizons(df).to_string(index=False))

  print("\n=== REAL HISTORICAL PRECIPITATION DETECTION (>= 0.2 mm/h) ===")
  print(evaluate_rain_hits(df, threshold_mm=0.2).to_string(index=False))

  # Show top 5 worst 3-day temperature busts
  df["abs_err_3d"] = (df["fc_3d"] - df["obs_temp"]).abs()
  worst = df.nlargest(5, "abs_err_3d")[["time", "obs_temp", "fc_1d", "fc_3d", "fc_7d", "abs_err_3d"]]
  print("\n=== TOP 5 LARGEST 3-DAY FORECAST MISSES ===")
  print(worst.to_string(index=False))

  plot_real_verification(df)
