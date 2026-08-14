"""Valorant Swiftplay Limit Enforcer with modern, polished UI."""

import base64
import json
import os
from pathlib import Path
import sys
import time
import tkinter as tk
from tkinter import font as tkfont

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
    """Displays a modern, polished countdown overlay before closing the game."""
    root = tk.Tk()
    root.title("Valorant Match Limit")
    root.geometry("520x300")
    root.attributes("-topmost", True)
    root.resizable(False, False)

    # Modern dark background with gradient effect
    root.configure(bg="#0a0e27")

    # Remove window decorations for cleaner look
    root.attributes("-alpha", 0.98)

    # Create custom font objects
    title_font = tkfont.Font(
        family="Segoe UI" if sys.platform == "win32" else "Helvetica",
        size=24,
        weight="bold"
    )
    subtitle_font = tkfont.Font(
        family="Segoe UI" if sys.platform == "win32" else "Helvetica",
        size=11,
        weight="normal"
    )
    timer_font = tkfont.Font(
        family="Courier New" if sys.platform == "win32" else "Courier",
        size=48,
        weight="bold"
    )

    # Main container with padding
    main_frame = tk.Frame(root, bg="#0a0e27")
    main_frame.pack(fill=tk.BOTH, expand=True, padx=30, pady=30)

    # Title with accent color (Valorant Red)
    title_label = tk.Label(
        main_frame,
        text="MATCH LIMIT REACHED",
        font=title_font,
        fg="#ff4655",
        bg="#0a0e27",
        justify=tk.CENTER
    )
    title_label.pack(pady=(0, 10))

    # Subtitle
    subtitle_label = tk.Label(
        main_frame,
        text="Your Swiftplay quota has been completed",
        font=subtitle_font,
        fg="#a8a8a8",
        bg="#0a0e27",
        justify=tk.CENTER
    )
    subtitle_label.pack(pady=(0, 25))

    # Progress bar container
    progress_frame = tk.Frame(main_frame, bg="#1a2847", height=8)
    progress_frame.pack(fill=tk.X, pady=(0, 20))
    progress_frame.pack_propagate(False)

    # Progress bar fill (will animate)
    progress_fill = tk.Frame(progress_frame, bg="#ff4655", height=8)
    progress_fill.pack(side=tk.LEFT, fill=tk.Y)
    progress_fill.pack_propagate(False)

    # Timer display (large centered number)
    remaining = 10
    timer_label = tk.Label(
        main_frame,
        text=str(remaining),
        font=timer_font,
        fg="#ff4655",
        bg="#0a0e27",
        justify=tk.CENTER
    )
    timer_label.pack(pady=(10, 15))

    # Subtitle below timer
    closing_label = tk.Label(
        main_frame,
        text="seconds until Valorant closes",
        font=subtitle_font,
        fg="#a8a8a8",
        bg="#0a0e27",
        justify=tk.CENTER
    )
    closing_label.pack(pady=(0, 20))

    # Separator line
    separator = tk.Frame(main_frame, bg="#1a2847", height=1)
    separator.pack(fill=tk.X, pady=(10, 15))
    separator.pack_propagate(False)

    # Bottom info text
    info_label = tk.Label(
        main_frame,
        text="Close this window to cancel",
        font=tkfont.Font(
            family="Segoe UI" if sys.platform == "win32" else "Helvetica",
            size=9
        ),
        fg="#666666",
        bg="#0a0e27",
        justify=tk.CENTER
    )
    info_label.pack()

    def update_countdown():
        nonlocal remaining
        remaining -= 1

        # Update timer number
        timer_label.config(text=str(remaining))

        # Update progress bar width (10 seconds = 100%)
        progress_width = int((10 - remaining) / 10 * 460)
        progress_fill.config(width=progress_width)

        # Change color as it gets closer (red when < 3 seconds)
        if remaining <= 3:
            timer_label.config(fg="#ff6b6b")
            progress_fill.config(bg="#ff6b6b")

        if remaining > 0:
            root.after(1000, update_countdown)
        else:
            root.destroy()
            kill_valorant()

    # Initial progress bar setup
    progress_fill.config(width=0)

    root.after(1000, update_countdown)
    root.mainloop()


def parse_score(val):
    """Safely converts score values from presence json to integers."""
    try:
        return int(val)
    except (ValueError, TypeError):
        return 0


def main():
    """Main state-monitoring loop tracking queue, rounds, and exit."""
    print("=== Valorant Swiftplay Limit Enforcer ===")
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

    print(
        f"[*] Monitoring active game state... "
        f"(Target: {TARGET_MATCHES} Swiftplay matches)\n"
    )

    while matches_played < TARGET_MATCHES:
        poll_delay = POLL_IDLE_SECONDS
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

                            # Extract from nested structures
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
