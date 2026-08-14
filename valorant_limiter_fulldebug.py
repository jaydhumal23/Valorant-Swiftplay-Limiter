"""Valorant Swiftplay Limit Enforcer - DEBUG VERSION with verbose state logging."""

import base64
import json
import os
from pathlib import Path
import sys
import time
import tkinter as tk

import requests
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

TARGET_MATCHES = 1
POLL_IDLE_SECONDS = 2.0
POLL_INGAME_SECONDS = 0.75
LOCK_DIR = (
    Path(os.getenv("LOCALAPPDATA", ""))
    / "Riot Games"
    / "Riot Client"
    / "Config"
)
LOCKFILE_PATH = LOCK_DIR / "lockfile"


def get_lockfile_data():
    """Reads port and auth password from the Riot Client lockfile."""
    if not LOCKFILE_PATH.exists():
        return None
    try:
        with open(LOCKFILE_PATH, "r", encoding="utf-8") as file:
            content = file.read().strip()
            parts = content.split(":")
            return {"port": parts[2], "password": parts[3]}
    except (IOError, IndexError):
        return None


def get_local_puuid(base_url, headers):
    """Retrieves the PUUID of the currently logged-in local player."""
    try:
        response = requests.get(
            f"{base_url}/chat/v1/session",
            headers=headers,
            verify=False,
            timeout=5,
        )
        if response.status_code == 200:
            return response.json().get("puuid")
    except requests.exceptions.RequestException:
        pass
    return None


def kill_valorant():
    """Terminates Valorant and the Riot Client processes forcefully."""
    print("\n[!] Closing Valorant...")
    os.system("taskkill /f /im VALORANT-Win64-Shipping.exe >nul 2>&1")
    os.system("taskkill /f /im VALORANT.exe >nul 2>&1")
    os.system("taskkill /f /im RiotClientServices.exe >nul 2>&1")
    print("[+] Game closed successfully.")


def show_warning_and_kill():
    """Displays a countdown overlay on screen before closing the game."""
    root = tk.Tk()
    root.title("Valorant Limiter")
    root.geometry("420x160")
    root.attributes("-topmost", True)
    root.resizable(False, False)
    root.configure(bg="#111111")

    remaining = 10

    title_label = tk.Label(
        root,
        text="SWIFTPLAY LIMIT REACHED",
        font=("Impact", 16),
        fg="#FF4655",
        bg="#111111",
    )
    title_label.pack(pady=(15, 5))

    timer_label = tk.Label(
        root,
        text=f"Closing Valorant in {remaining} seconds...",
        font=("Arial", 12, "bold"),
        fg="#FFFFFF",
        bg="#111111",
    )
    timer_label.pack(pady=10)

    def update_countdown():
        nonlocal remaining
        remaining -= 1
        if remaining > 0:
            timer_label.config(
                text=f"Closing Valorant in {remaining} seconds..."
            )
            root.after(1000, update_countdown)
        else:
            root.destroy()
            kill_valorant()

    root.after(1000, update_countdown)
    root.mainloop()


def parse_score(val):
    """Safely converts score values from presence json to integers."""
    try:
        return int(val)
    except (ValueError, TypeError):
        return 0


def main():
    """Main state-monitoring loop with DEBUG output."""
    print("=== Valorant Swiftplay Limit Enforcer (DEBUG MODE - FIXED) ===")
    print("[*] Waiting for Riot Client / Valorant to start...")

    lockfile = None
    while not lockfile:
        lockfile = get_lockfile_data()
        if not lockfile:
            time.sleep(3)

    print(f"[+] Connected to local Riot Client (Port: {lockfile['port']})")

    auth_str = f"riot:{lockfile['password']}"
    encoded_auth = base64.b64encode(auth_str.encode()).decode()
    headers = {"Authorization": f"Basic {encoded_auth}"}
    base_url = f"https://127.0.0.1:{lockfile['port']}"

    local_puuid = None
    while not local_puuid:
        local_puuid = get_local_puuid(base_url, headers)
        if not local_puuid:
            time.sleep(2)

    print(f"[+] Local Player Identified! (ID: {local_puuid[:8]}...)")

    matches_played = 0
    in_swiftplay = False
    in_queue = False
    in_pregame = False
    last_logged_queue = None
    current_round = 0
    debug_poll_count = 0

    print(
        f"[*] Monitoring active game state (DEBUG ON)... "
        f"(Target: {TARGET_MATCHES} Swiftplay matches)\n"
    )

    while matches_played < TARGET_MATCHES:
        poll_delay = POLL_IDLE_SECONDS
        debug_poll_count += 1
        try:
            response = requests.get(
                f"{base_url}/chat/v4/presences",
                headers=headers,
                verify=False,
                timeout=5,
            )

            if response.status_code == 200:
                presences = response.json().get("presences", [])

                for player in presences:
                    if (
                        player.get("puuid") == local_puuid
                        and player.get("private")
                    ):
                        try:
                            raw_private = base64.b64decode(
                                player["private"]
                            ).decode("utf-8")
                            data = json.loads(raw_private)

                            # FIXED: Extract from nested structures
                            match_data = data.get("matchPresenceData", {})
                            party_data = data.get("partyPresenceData", {})

                            loop_state = match_data.get(
                                "sessionLoopState", ""
                            )
                            party_state = party_data.get("partyState", "")
                            raw_queue = (
                                data.get("queueId")
                                or match_data.get("queueId")
                                or ""
                            )
                            queue_id = str(raw_queue).lower()

                            # DEBUG: Print state every 10 polls
                            if debug_poll_count % 10 == 0:
                                print(
                                    f"[DEBUG POLL #{debug_poll_count}] "
                                    f"loop_state={loop_state!r}, "
                                    f"party_state={party_state!r}, "
                                    f"queue_id={queue_id!r}, "
                                    f"in_queue={in_queue}, "
                                    f"in_pregame={in_pregame}, "
                                    f"in_swiftplay={in_swiftplay}"
                                )

                            if queue_id and queue_id != last_logged_queue:
                                last_logged_queue = queue_id
                                print(
                                    f"[*] Queue Mode Selected in Lobby: "
                                    f"{queue_id}"
                                )

                            # 1. Queue Start
                            if party_state == "MATCHMAKING" and not in_queue:
                                in_queue = True
                                print(
                                    f"[*] Started Queue Search for "
                                    f"{queue_id.upper()}..."
                                )

                            # Cancelled Queue
                            elif (
                                party_state != "MATCHMAKING"
                                and in_queue
                                and loop_state == "MENUS"
                            ):
                                in_queue = False
                                print("[*] Cancelled Queue Search.")

                            # 2. Match Found / Agent Select
                            if loop_state == "PREGAME" and not in_pregame:
                                in_pregame = True
                                in_queue = False
                                print(
                                    f"\n[+] Match Found! Entered Agent "
                                    f"Select ({queue_id.upper()})"
                                )

                            # 3. Match Started / In Game
                            if (
                                loop_state == "INGAME"
                                and queue_id == "swiftplay"
                            ):
                                if not in_swiftplay:
                                    in_swiftplay = True
                                    in_pregame = False
                                    current_round = 0
                                    print(
                                        f"[+] Match Started! Loaded into map "
                                        f"(Swiftplay Match "
                                        f"#{matches_played + 1})"
                                    )

                                ally_score = parse_score(
                                    data.get("partyOwnerMatchScoreAllyTeam")
                                )
                                enemy_score = parse_score(
                                    data.get("partyOwnerMatchScoreEnemyTeam")
                                )
                                total_rounds = ally_score + enemy_score
                                poll_delay = POLL_INGAME_SECONDS

                                if total_rounds > current_round:
                                    if total_rounds - current_round > 1:
                                        for missed_round in range(
                                            current_round + 1,
                                            total_rounds,
                                        ):
                                            print(
                                                f"    └─ Round {missed_round} "
                                                f"finished! "
                                                f"(Caught up after delayed "
                                                f"presence update)"
                                            )
                                    current_round = total_rounds
                                    print(
                                        f"    └─ Round {current_round} "
                                        f"finished! (Score: Ally "
                                        f"{ally_score} - "
                                        f"{enemy_score} Enemy)"
                                    )

                            # DEBUG: Log when in_swiftplay=True but not hitting INGAME check
                            if in_swiftplay and loop_state != "INGAME":
                                print(
                                    f"[DEBUG] in_swiftplay=True but "
                                    f"loop_state={loop_state!r} (not INGAME)"
                                )

                            # 4. Returned to Lobby
                            elif loop_state == "MENUS" and in_swiftplay:
                                in_swiftplay = False
                                in_pregame = False
                                in_queue = False
                                matches_played += 1
                                print(
                                    "  └─ Match Finished! Returned to Lobby."
                                )
                                print(
                                    f"[✓] Swiftplay match completed! "
                                    f"({matches_played}/{TARGET_MATCHES})\n"
                                )

                        except (
                            json.JSONDecodeError,
                            UnicodeDecodeError,
                            KeyError,
                        ):
                            pass

        except requests.exceptions.RequestException:
            if not get_lockfile_data():
                print("[-] Riot Client closed manually. Exiting script.")
                sys.exit(0)

        time.sleep(poll_delay)

    show_warning_and_kill()


if __name__ == "__main__":
    main()
