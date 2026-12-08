import json
import re
import urllib.request

URL = "https://przemienniki.eu/api/export/json?mode=fm,dstar&status=working"
OUTPUT_FILE = "Rpt_PL_FM_Dstar.csv"


NETWORK_MAP = {
    "fmpoland": "FMPoland",
    "fmlink": "FMLink",
    "echolink": "Echolink",
    "minilink": "MiniLink",
    "extremelink": "ExtremeL",
}


def in_allowed_bands(freq):
  if not freq or isinstance(freq, bool):
    return False
  f = float(freq)
  return (
      (144.0 <= f <= 146.0)
      or (430.0 <= f <= 440.0)
      or (1240.0 <= f <= 1300.0)
  )


def fmt_num(val, decimals=6):
  return f"{float(val):.{decimals}f}".replace(".", ",")


def main():
  req = urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0"})
  with urllib.request.urlopen(req, timeout=30) as resp:
    data = json.loads(resp.read().decode("utf-8"))

  groups = {}

  for item in data:
    callsign = (item.get("callsign") or "").strip()
    m = re.match(r"^SR([1-9])", callsign, re.IGNORECASE)
    if not m:
      continue
    district = int(m.group(1))

    tx = item.get("tx_frequency")
    rx = item.get("rx_frequency")

    if not in_allowed_bands(tx):
      continue
    if rx and not isinstance(rx, bool) and not in_allowed_bands(rx):
      continue

    modes = [x.lower() for x in (item.get("modes") or [])]
    networks = [x.lower() for x in (item.get("networks") or [])]

    sub_name = ""
    for net in networks:
      if net in NETWORK_MAP:
        sub_name = NETWORK_MAP[net]
        break

    duplex_raw = item.get("duplex")
    if duplex_raw == "-":
      dup = "DUP-"
    elif duplex_raw == "+":
      dup = "DUP+"
    else:
      dup = "OFF"

    offset_raw = item.get("offset")
    offset = (
        fmt_num(offset_raw, 6)
        if (offset_raw and not isinstance(offset_raw, bool))
        else "0,000000"
    )
    freq = fmt_num(tx, 6)

    coords = item.get("coordinates")
    if isinstance(coords, list) and len(coords) == 2:
      pos = "Exact"
      lat = fmt_num(coords[0], 6)
      lon = fmt_num(coords[1], 6)
    else:
      pos = "None"
      lat = "0,000000"
      lon = "0,000000"

    base_call = callsign.split("-")[0][:6]

    # FM
    if "fm" in modes:
      ctcss = item.get("rx_ctcss") or item.get("tx_ctcss")
      if ctcss and not isinstance(ctcss, bool):
        tone = "TONE"
        rpt_tone = f"{float(ctcss):.1f}".replace(".", ",") + "Hz"
      else:
        tone = "OFF"
        rpt_tone = "88,5Hz"

      rpt_call = base_call if not sub_name else ""
      row = [
          callsign,
          sub_name,
          rpt_call,
          "",
          "",
          freq,
          dup,
          offset,
          "FM",
          tone,
          rpt_tone,
          "YES",
          pos,
          lat,
          lon,
          "--:--",
      ]
      groups.setdefault((district, "FM"), []).append(row)

    # D-STAR
    if "dstar" in modes:
      gw_call = f"{base_call:<7}G"
      row = [
          callsign,
          sub_name,
          base_call,
          gw_call,
          "",
          freq,
          dup,
          offset,
          "DV",
          "OFF",
          "67,0Hz",
          "YES",
          pos,
          lat,
          lon,
          "--:--",
      ]
      groups.setdefault((district, "Dstar"), []).append(row)

  header = (
      "Group No;Group Name;Name;Sub Name;Repeater Call Sign;Gateway Call Sign;"
      "Gateway IP Address;Frequency;Dup;Offset;Mode;TONE;Repeater Tone;RPT1USE;"
      "Position;Latitude;Longitude;UTC Offset"
  )

  lines = [header]
  group_no = 1
  for district in range(1, 10):
    for rpt_type in ("FM", "Dstar"):
      rows = groups.get((district, rpt_type), [])
      if not rows:
        continue
      rows.sort(key=lambda r: r[0])
      group_name = f"PL {district} {rpt_type}"
      for r in rows:
        lines.append(";".join([str(group_no), group_name] + r))
      group_no += 1

  with open(OUTPUT_FILE, "w", encoding="utf-8", newline="") as f:
    f.write("\r\n".join(lines) + "\r\n")

  print(
      f"Gotowe: zapisano {len(lines) - 1} przemienników w {group_no - 1}"
      f" grupach do pliku {OUTPUT_FILE}."
  )


if __name__ == "__main__":
  main()
