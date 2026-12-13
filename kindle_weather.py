#!/usr/bin/env python3
"""Render a grayscale weather screensaver PNG (1072x1448) for a jailbroken
Kindle 11th gen (6" 300ppi). Data: Open-Meteo (no API key).

Usage:
    python3 make_weather.py [--location nyc|lakehouse] [--out weather.png]
"""
import argparse
import json
import sys
import urllib.request
from datetime import datetime
from zoneinfo import ZoneInfo

from PIL import Image, ImageDraw, ImageFont

W, H = 1072, 1448
TZ = ZoneInfo("America/New_York")

LOCATIONS = {
    "nyc": {"name": "Battery Park City", "lat": 40.7115, "lon": -74.0163},
    "lakehouse": {"name": "Newfoundland, NJ", "lat": 41.0119, "lon": -74.4785},
}

# WMO weather codes -> short label
WMO = {
    0: "Clear", 1: "Mostly clear", 2: "Partly cloudy", 3: "Overcast",
    45: "Fog", 48: "Fog",
    51: "Light drizzle", 53: "Drizzle", 55: "Heavy drizzle",
    56: "Freezing drizzle", 57: "Freezing drizzle",
    61: "Light rain", 63: "Rain", 65: "Heavy rain",
    66: "Freezing rain", 67: "Freezing rain",
    71: "Light snow", 73: "Snow", 75: "Heavy snow", 77: "Snow grains",
    80: "Light showers", 81: "Showers", 82: "Heavy showers",
    85: "Snow showers", 86: "Snow showers",
    95: "Thunderstorm", 96: "T-storm + hail", 99: "T-storm + hail",
}

FONT_DIR = "/usr/share/fonts/truetype/dejavu"
REG = f"{FONT_DIR}/DejaVuSans.ttf"
BOLD = f"{FONT_DIR}/DejaVuSans-Bold.ttf"


def font(path, size):
    return ImageFont.truetype(path, size)


def fetch(loc):
    url = (
        "https://api.open-meteo.com/v1/forecast"
        f"?latitude={loc['lat']}&longitude={loc['lon']}"
        "&current=temperature_2m,apparent_temperature,weather_code,"
        "wind_speed_10m,relative_humidity_2m"
        "&hourly=temperature_2m,precipitation_probability,weather_code"
        "&daily=weather_code,temperature_2m_max,temperature_2m_min,"
        "precipitation_probability_max,sunrise,sunset"
        "&temperature_unit=fahrenheit&wind_speed_unit=mph"
        "&timezone=America%2FNew_York&forecast_days=6"
    )
    req = urllib.request.Request(url, headers={"User-Agent": "kindle-weather/1.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def cond(code):
    return WMO.get(int(code), "—")


def center(draw, cx, y, text, fnt, fill=0):
    draw.text((cx, y), text, font=fnt, fill=fill, anchor="ma")
    return y + draw.textbbox((0, 0), text, font=fnt)[3]


def render(data, loc):
    now = datetime.now(TZ)
    cur = data["current"]
    daily = data["daily"]
    hourly = data["hourly"]

    img = Image.new("L", (W, H), 255)
    d = ImageDraw.Draw(img)
    M = 64  # side margin

    # Header: location + date
    y = 40
    y = center(d, W // 2, y, loc["name"], font(BOLD, 60)) + 6
    y = center(d, W // 2, y, now.strftime("%A, %B %-d"), font(REG, 42), fill=60) + 24
    d.line([(M, y), (W - M, y)], fill=0, width=4)
    y += 18

    # Current conditions: big temp left-of-center, details right
    temp = round(cur["temperature_2m"])
    big = font(BOLD, 250)
    d.text((M, y), f"{temp}°", font=big, fill=0, anchor="la")
    tx = M + d.textbbox((0, 0), f"{temp}°", font=big)[2] + 36
    dy = y + 16
    for line, fnt in [
        (cond(cur["weather_code"]), font(BOLD, 56)),
        (f"Feels like {round(cur['apparent_temperature'])}°", font(REG, 44)),
        (f"H {round(daily['temperature_2m_max'][0])}°   "
         f"L {round(daily['temperature_2m_min'][0])}°", font(REG, 44)),
        (f"Wind {round(cur['wind_speed_10m'])} mph", font(REG, 44)),
        (f"Humidity {round(cur['relative_humidity_2m'])}%", font(REG, 44)),
    ]:
        d.text((tx, dy), line, font=fnt, fill=0, anchor="la")
        dy += 62
    y += 322

    # Sunrise / sunset
    sr = datetime.fromisoformat(daily["sunrise"][0]).strftime("%-I:%M %p")
    ss = datetime.fromisoformat(daily["sunset"][0]).strftime("%-I:%M %p")
    y = center(d, W // 2, y, f"Sunrise {sr}    Sunset {ss}", font(REG, 40), fill=60) + 22
    d.line([(M, y), (W - M, y)], fill=0, width=4)
    y += 18

    # Next 8 hours, columns
    y = center(d, W // 2, y, "Next hours", font(BOLD, 46)) + 14
    cur_hour = now.replace(minute=0, second=0, microsecond=0)
    idx = [i for i, t in enumerate(hourly["time"])
           if datetime.fromisoformat(t).replace(tzinfo=TZ) >= cur_hour][:8]
    col_w = (W - 2 * M) // 8
    for j, i in enumerate(idx):
        cx = M + col_w * j + col_w // 2
        hr = datetime.fromisoformat(hourly["time"][i])
        label = "Now" if j == 0 else hr.strftime("%-I%p").lower()
        center(d, cx, y, label, font(REG, 36), fill=60)
        center(d, cx, y + 46, f"{round(hourly['temperature_2m'][i])}°",
               font(BOLD, 52))
        pp = hourly["precipitation_probability"][i]
        if pp is not None and pp >= 10:
            center(d, cx, y + 110, f"{round(pp)}%", font(REG, 34), fill=60)
    y += 148
    d.line([(M, y), (W - M, y)], fill=0, width=4)
    y += 18

    # 5-day outlook rows
    y = center(d, W // 2, y, "5-day outlook", font(BOLD, 46)) + 18
    lows = daily["temperature_2m_min"][1:6]
    highs = daily["temperature_2m_max"][1:6]
    span_lo, span_hi = min(lows), max(highs)
    bar_x0, bar_x1 = 560, 880
    for k in range(1, 6):
        day = datetime.fromisoformat(daily["time"][k]).strftime("%a")
        d.text((M, y), day, font=font(BOLD, 50), fill=0, anchor="la")
        d.text((190, y + 4), cond(daily["weather_code"][k]),
               font=font(REG, 40), fill=0, anchor="la")
        lo, hi = lows[k - 1], highs[k - 1]
        # temperature range bar
        bx0 = bar_x0 + (lo - span_lo) / max(span_hi - span_lo, 1) * (bar_x1 - bar_x0)
        bx1 = bar_x0 + (hi - span_lo) / max(span_hi - span_lo, 1) * (bar_x1 - bar_x0)
        d.rounded_rectangle([bar_x0, y + 18, bar_x1, y + 38], radius=10,
                            outline=140, width=3)
        d.rounded_rectangle([bx0, y + 18, max(bx1, bx0 + 20), y + 38],
                            radius=10, fill=0)
        d.text((bar_x0 - 18, y + 2), f"{round(lo)}°", font=font(REG, 42),
               fill=60, anchor="ra")
        d.text((bar_x1 + 18, y + 2), f"{round(hi)}°", font=font(BOLD, 42),
               fill=0, anchor="la")
        pp = daily["precipitation_probability_max"][k]
        if pp is not None and pp >= 10:
            d.text((W - M, y + 54), f"rain {round(pp)}%",
                   font=font(REG, 34), fill=60, anchor="ra")
        y += 90

    # Footer
    y = H - 96
    d.line([(M, y), (W - M, y)], fill=0, width=4)
    center(d, W // 2, y + 18,
           f"Updated {now.strftime('%-I:%M %p')} ET", font(REG, 40), fill=60)
    return img


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--location", choices=LOCATIONS, default="nyc")
    ap.add_argument("--out", default="weather.png")
    args = ap.parse_args()
    loc = LOCATIONS[args.location]
    img = render(fetch(loc), loc)
    img.save(args.out, optimize=True)
    print(f"wrote {args.out}: {img.size[0]}x{img.size[1]} mode={img.mode}")


if __name__ == "__main__":
    sys.exit(main())
