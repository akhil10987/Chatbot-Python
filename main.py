"""
Akhil's Pygame AI Chatbot
-------------------------
Install:  pip install -r requirements.txt
Run:      python main.py

Uses an OpenAI-compatible Chat Completions API. Enter your API key in the
window; it is kept only in memory and is never written to disk.
"""

import os
import sys
import threading
from pathlib import Path

import pygame
import requests

WIDTH, HEIGHT = 960, 680
BG = (18, 20, 29)
PANEL = (27, 30, 43)
PANEL_2 = (35, 39, 55)
TEXT = (238, 240, 248)
MUTED = (151, 159, 180)
ACCENT = (117, 104, 255)
GREEN = (72, 190, 145)
RED = (235, 100, 110)
WHITE = (255, 255, 255)
FONT_NAME = None
MAX_FILE_CHARS = 12000

pygame.init()
pygame.display.set_caption("Akhil's AI Chatbot")
screen = pygame.display.set_mode((WIDTH, HEIGHT), pygame.RESIZABLE)
clock = pygame.time.Clock()
font = pygame.font.Font(FONT_NAME, 18)
small = pygame.font.Font(FONT_NAME, 14)
tiny = pygame.font.Font(FONT_NAME, 12)
title_font = pygame.font.Font(FONT_NAME, 25)

api_key = ""
endpoint = "https://api.openai.com/v1/chat/completions"
model = "gpt-4o-mini"
messages = []
attachments = []
status = "Enter your API key and press Connect."
busy = False
response_scroll = 0
input_text = ""
active_field = "message"
show_key = False
last_error = ""


def draw_text(surface, value, x, y, color=TEXT, use_font=font):
    surface.blit(use_font.render(str(value), True, color), (x, y))


def wrap_text(value, use_font, max_width):
    lines = []
    for paragraph in str(value).splitlines() or [""]:
        words = paragraph.split()
        if not words:
            lines.append("")
            continue
        line = words[0]
        for word in words[1:]:
            candidate = line + " " + word
            if use_font.size(candidate)[0] <= max_width:
                line = candidate
            else:
                lines.append(line)
                line = word
        lines.append(line)
    return lines


def rounded(surface, color, rect, radius=12, border=None):
    pygame.draw.rect(surface, color, rect, border_radius=radius)
    if border:
        pygame.draw.rect(surface, border, rect, 1, border_radius=radius)


def add_file(path):
    global status
    try:
        file_path = Path(path)
        if not file_path.is_file():
            return
        if any(item["name"] == file_path.name for item in attachments):
            status = "That file is already attached."
            return
        item = {"name": file_path.name, "content": ""}
        if file_path.suffix.lower() in {
            ".txt", ".py", ".js", ".html", ".css", ".json", ".csv",
            ".md", ".xml", ".yaml", ".yml", ".log"
        }:
            try:
                item["content"] = file_path.read_text(
                    encoding="utf-8", errors="replace"
                )[:MAX_FILE_CHARS]
            except OSError:
                item["content"] = "[Could not read this file as text.]"
        else:
            item["content"] = (
                "[File attached by name. This simple chatbot does not upload "
                "binary file contents.]"
            )
        attachments.append(item)
        status = f"Attached {file_path.name}"
    except Exception as exc:
        status = f"Could not attach file: {exc}"


def send_request(user_text, file_items, key, url, model_name):
    global busy, status
    try:
        content = user_text.strip()
        if file_items:
            file_parts = []
            for item in file_items:
                file_parts.append(
                    f"\n\n--- Attached file: {item['name']} ---\n"
                    f"{item['content']}"
                )
            content += "".join(file_parts)
        if not content:
            status = "Type a message or attach a text file first."
            busy = False
            return

        payload_messages = list(messages)
        payload_messages.append({"role": "user", "content": content})
        headers = {
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
        }
        response = requests.post(
            url.strip(),
            headers=headers,
            json={
                "model": model_name.strip(),
                "messages": payload_messages,
                "temperature": 0.7,
            },
            timeout=90,
        )
        response.raise_for_status()
        data = response.json()
        answer = data["choices"][0]["message"]["content"]
        if isinstance(answer, list):
            answer = "\n".join(
                part.get("text", "") for part in answer
                if isinstance(part, dict)
            )
        messages.append({"role": "user", "content": content})
        messages.append({"role": "assistant", "content": str(answer)})
        status = "Reply received."
    except requests.exceptions.Timeout:
        status = "The request timed out. Try again."
    except requests.exceptions.RequestException as exc:
        detail = str(exc)
        try:
            detail = exc.response.json().get("error", {}).get("message", detail)
        except Exception:
            pass
        status = f"API error: {detail[:180]}"
    except (KeyError, IndexError, ValueError) as exc:
        status = f"Unexpected API response: {exc}"
    except Exception as exc:
        status = f"Error: {exc}"
    finally:
        busy = False


def begin_send():
    global busy, status, input_text, attachments
    if busy:
        return
    if not api_key.strip():
        status = "Add your API key in the API Key box first."
        return
    if not endpoint.strip() or not model.strip():
        status = "Enter an API URL and model name."
        return
    text_to_send = input_text
    files_to_send = list(attachments)
    if not text_to_send.strip() and not files_to_send:
        return
    busy = True
    input_text = ""
    attachments = []
    status = "Thinking..."
    thread = threading.Thread(
        target=send_request,
        args=(text_to_send, files_to_send, api_key, endpoint, model),
        daemon=True,
    )
    thread.start()


def draw_button(label, rect, color=ACCENT, enabled=True):
    rounded(screen, color if enabled else PANEL_2, rect, 10)
    text_surface = font.render(label, True, WHITE if enabled else MUTED)
    screen.blit(text_surface, text_surface.get_rect(center=rect.center))


def draw_input(label, value, rect, field_name, secret=False):
    focused = active_field == field_name
    draw_text(screen, label, rect.x, rect.y - 22, MUTED, small)
    rounded(screen, PANEL_2, rect, 9, ACCENT if focused else None)
    shown = ("•" * len(value)) if secret and not show_key else value
    if secret and show_key:
        shown = value
    if not shown:
        shown = "Click to type..."
    shown = shown[-max(1, int((rect.w - 18) / 9)):]
    draw_text(screen, shown, rect.x + 10, rect.y + 9, MUTED if not value else TEXT, small)


def draw_chat(chat_rect):
    rounded(screen, PANEL, chat_rect, 14)
    old_clip = screen.get_clip()
    screen.set_clip(chat_rect.inflate(-16, -14))
    y = chat_rect.y + 14 - response_scroll
    max_width = chat_rect.w - 52
    for item in messages:
        role = item["role"]
        label = "YOU" if role == "user" else "AI"
        bubble_color = (54, 49, 91) if role == "user" else PANEL_2
        lines = wrap_text(item["content"], small, max_width - 30)
        bubble_h = 38 + len(lines) * 20
        bubble_w = min(max_width, max(110, max(
            (small.size(line)[0] for line in lines), default=100
        ) + 30))
        x = chat_rect.right - bubble_w - 18 if role == "user" else chat_rect.x + 18
        bubble = pygame.Rect(x, y, bubble_w, bubble_h)
        rounded(screen, bubble_color, bubble, 12)
        draw_text(screen, label, x + 14, y + 9, GREEN if role == "assistant" else (190, 178, 255), tiny)
        line_y = y + 27
        for line in lines:
            draw_text(screen, line, x + 14, line_y, TEXT, small)
            line_y += 20
        y += bubble_h + 14
    if not messages:
        draw_text(screen, "Your conversation will appear here.", chat_rect.x + 22,
                  chat_rect.y + 24, MUTED, small)
        draw_text(screen, "Add your API key, then send a message.", chat_rect.x + 22,
                  chat_rect.y + 50, MUTED, small)
    screen.set_clip(old_clip)


def main():
    global api_key, endpoint, model, input_text, active_field
    global status, show_key, response_scroll, screen, WIDTH, HEIGHT

    running = True
    while running:
        WIDTH, HEIGHT = screen.get_size()
        screen.fill(BG)

        # Header
        draw_text(screen, "AI CHATBOT", 24, 18, TEXT, title_font)
        draw_text(screen, "Powered by your chosen AI API", 26, 49, MUTED, small)
        draw_text(screen, status, 24, 77,
                  RED if status.startswith(("API error", "Error")) else GREEN, tiny)

        # Settings row
        draw_input("API KEY", api_key, pygame.Rect(24, 116, 300, 38), "key", True)
        draw_input("API URL", endpoint, pygame.Rect(340, 116, 390, 38), "endpoint")
        draw_input("MODEL", model, pygame.Rect(746, 116, max(150, WIDTH - 770), 38), "model")
        draw_button("Show" if not show_key else "Hide",
                    pygame.Rect(278, 160, 46, 25), PANEL_2)
        draw_text(screen, "OpenAI-compatible endpoint", 340, 160, MUTED, tiny)

        # Chat panel
        chat_rect = pygame.Rect(24, 194, WIDTH - 48, HEIGHT - 300)
        draw_chat(chat_rect)

        # Attachment chips
        chip_y = HEIGHT - 94
        x = 24
        for item in attachments:
            label = item["name"][:22] + "  x"
            chip_w = min(220, small.size(label)[0] + 22)
            rounded(screen, PANEL_2, pygame.Rect(x, chip_y, chip_w, 26), 8)
            draw_text(screen, label, x + 10, chip_y + 5, TEXT, tiny)
            x += chip_w + 8

        # Message input and send button
        message_rect = pygame.Rect(24, HEIGHT - 58, WIDTH - 150, 42)
        rounded(screen, PANEL_2, message_rect, 10, ACCENT if active_field == "message" else None)
        shown_input = input_text[-max(1, int((message_rect.w - 24) / 9)):]
        draw_text(screen, shown_input or "Type a message...  |  Drop files into the window",
                  message_rect.x + 12, message_rect.y + 12,
                  TEXT if input_text else MUTED, small)
        draw_button("Send", pygame.Rect(WIDTH - 112, HEIGHT - 58, 88, 42),
                    GREEN, not busy)
        pygame.display.flip()

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False

            elif event.type == pygame.VIDEORESIZE:
                screen = pygame.display.set_mode(event.size, pygame.RESIZABLE)

            elif event.type == pygame.DROPFILE:
                add_file(event.file)

            elif event.type == pygame.MOUSEWHEEL:
                response_scroll = max(0, response_scroll - event.y * 35)

            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                mx, my = event.pos
                if pygame.Rect(24, 116, 300, 38).collidepoint(mx, my):
                    active_field = "key"
                elif pygame.Rect(340, 116, 390, 38).collidepoint(mx, my):
                    active_field = "endpoint"
                elif pygame.Rect(746, 116, max(150, WIDTH - 770), 38).collidepoint(mx, my):
                    active_field = "model"
                elif pygame.Rect(278, 160, 46, 25).collidepoint(mx, my):
                    show_key = not show_key
                elif pygame.Rect(24, HEIGHT - 58, WIDTH - 150, 42).collidepoint(mx, my):
                    active_field = "message"
                elif pygame.Rect(WIDTH - 112, HEIGHT - 58, 88, 42).collidepoint(mx, my):
                    begin_send()
                elif HEIGHT - 94 <= my <= HEIGHT - 68:
                    x = 24
                    for item in list(attachments):
                        chip_w = min(220, small.size(item["name"][:22] + "  x")[0] + 22)
                        if pygame.Rect(x, HEIGHT - 94, chip_w, 26).collidepoint(mx, my):
                            attachments.remove(item)
                            break
                        x += chip_w + 8

            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    active_field = "message"
                elif event.key == pygame.K_RETURN and active_field == "message":
                    begin_send()
                elif event.key == pygame.K_BACKSPACE:
                    if active_field == "key":
                        api_key = api_key[:-1]
                    elif active_field == "endpoint":
                        endpoint = endpoint[:-1]
                    elif active_field == "model":
                        model = model[:-1]
                    elif active_field == "message":
                        input_text = input_text[:-1]
                elif event.key == pygame.K_v and (event.mod & pygame.KMOD_CTRL):
                    # Pygame's clipboard support varies by platform; typing/paste
                    # is handled by the platform when available.
                    pass
                else:
                    if event.unicode and event.unicode.isprintable():
                        if active_field == "key":
                            api_key += event.unicode
                        elif active_field == "endpoint":
                            endpoint += event.unicode
                        elif active_field == "model":
                            model += event.unicode
                        elif active_field == "message":
                            input_text += event.unicode

        clock.tick(60)

    pygame.quit()
    sys.exit()


if __name__ == "__main__":
    main()
