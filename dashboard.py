Chat
Mediathek
Bilder
Geplant
Schüler*innen/Studierende
Mehr
Neues Notebook
Code-Review und Verbesserungs-Vorschläge
Dashboard-Code Optimierung und Vorschau
Überholvorgang auf der Autobahn
Lockeres Gespräch Zum Start
Erklärung zum Halteverbot an Fußgängerüberwegen
Motorradhelm-Lösung und Begründung
Fußballschuhe für breite Füße
Wiederholung A1-Theorieprüfung: Ablauf und Tipps
Parkverbot an Kreuzungen mit Radweg
Anpassung der Vorlage für Beta
Prozentrechnung: 10 Prozent von 228
Lösung für Fahrschulfrage
Halten in zweiter Reihe
Verkehrsrechtliche Verantwortlichkeit von Fahrzeughaltern
Umweltschonende Maßnahmen im Kfz-Bereich
Samurai-Design-Farbänderungs-Prompt für Design-Anpassung
Passende Antworten Zur Zusammenarbeit
AirPods-Bass in Spotify einstellen
Preis und Ausstattung Beta RR 125 R
Erklärung zu Verkehrszeichen Rollsplitt
Verhalten gegenüber blinden Fußgängern
Beta RR 125 LC Top Speed
Alternative Frage für Frage 2
Claude Code Jarvis System-Prompt
EU-Dekor-Hersteller für 125er Supermotos
Parallelogramm und zentrische Streckung
Modern Streetwear Bedroom Storage Setup
Gekickt vom Discord-Server: Was tun?
Roblox-Gutscheine kaufen mit 16 Jahren
Theoriefrage zu körperlichen Beeinträchtigungen
Dauer der Hautbildverbesserung mit Wirkstoffen
Bedeutungsloser Systemtest
GitHub-Rate-Limit beim Bot-Hosting
Aktivitäten
Pasing-Obermenzing, München, Deutschland Anhand deiner IP-Adresse
Unterhaltung mit Gemini

hier ist mein html code

Dein HTML-Code (NXRS — All-in-One Bot Control Center (96 Module)) ist bereits sehr sauber aufgebaut und bringt ein konsistentes Dark-Mode-Design, localStorage-Persistenz, einen Fraktionsmanager, Live-Ereignis-Simulator sowie einen Embed-Builder mit.   
nxrs_all_in_one_bot_control_center_96_module.html

Mir sind beim Durchsehen allerdings ein paar technische Bugs, UX-Schwächen und Sicherheits-/Robustheitspunkte aufgefallen, die du leicht beheben kannst:
1. Gefundene Bugs & Logikfehler

    Ereignis-Simulator (simulateEvent) vs. Embed-Builder (simulateSendEmbed): Beide pushen Logs mit group: "FACTION" und tag: "EMBED" bzw. "FRAKTION", obwohl bei simulateSendEmbed() ein allgemeines Modul-Embed gesendet wird. Das verfälscht den Filter „Fraktionen“ im Ereignis-Simulator. Besser: Eine eigene Gruppe wie "SYSTEM" oder "EMBED" einführen.   
    nxrs_all_in_one_bot_control_center_96_module.html

    selectServer() aktualisiert den Embed-Builder nicht: Wenn ein neuer Server ausgewählt wird und gerade ein Modul mit Live-Embed-Vorschau offen ist, wird renderEmbedPreview() nicht automatisch neu gerendert, obwohl {server} und {memberCount} im Embed verwendet werden können.   
    nxrs_all_in_one_bot_control_center_96_module.html

    Kein Reset des shiftInterval bei resetAllLocalStorage(): Falls ein Schicht-Timer läuft und der Nutzer auf „Standard setzen“ klickt, läuft shiftInterval im Hintergrund weiter (state.shiftActive wird zwar auf false gesetzt, aber der Intervall-Callback läuft trotzdem jede Sekunde).   
    nxrs_all_in_one_bot_control_center_96_module.html

    event.stopPropagation() bzw. Inline-Handler: In renderFactionsView() sind viele onclick-Handler als Strings mit IDs gebaut (selectFactionDetail('${fac.id}')). Das funktioniert zwar für IDs wie fac-1, ist bei Nutzereingaben aber fehleranfälliger als Event-Delegation oder sauberes Escaping in JS-Strings.

    Doppelte id-Vergabe bei schnellem Klicken: Date.now() als ID kann bei zwei schnellen Aktionen in derselben Millisekunde kollidieren. Besser: ${Date.now()}-${Math.random().toString(36).slice(2, 6)}.

2. Styling & Accessibility (Barrierefreiheit)

    Globaler * { color: #ffffff; font-weight: 700; } Selektor: Das überschreibt viele feinere Typografie- und Kontrastabstufungen (z. B. Platzhalter, dezente Labels, Badges) und macht alles gleichförmig fett. Statt * hart auf color: #ffffff und font-weight: 700 zu zwingen, ist es sauberer, body zu setzen und gezielt mit Tailwind- oder CSS-Klassen zu arbeiten.

    Bilder im Embed-Builder (<img id="dc-preview-image">): Wenn jemand eine Bild-URL eingibt, die nicht lädt (z. B. blockiert durch CORS/Hotlinking oder ungültig), bleibt ein kaputtes Bildsymbol stehen. Ein onerror-Handler (this.classList.add('hidden')) verhindert das.

    Tastatur-/Modal-Bedienung: Die Modale (#add-server-modal, #premium-modal) schließen aktuell nur über den ✕-Button, nicht über die ESC-Taste oder einen Klick auf den dunklen Hintergrund.

3. Sinnvolle Erweiterungen für dein Control Center

    JSON-Export & Import: Da alles in localStorage liegt, wäre ein Button zum Exportieren/Importieren der Konfiguration (inkl. Fraktionen, Modulen und Embeds) extrem praktisch als Backup oder zum Teilen zwischen Servern.

    Suchfeld auch im Katalog & Fraktionsmanager: Aktuell filtert #module-search-input vor allem die Seitenleiste; ein Filter für Fraktionen nach Name/Kürzel/Status wäre beim Wachsen der Liste hilfreich.

Möchtest du, dass ich dir direkt eine überarbeitete Version des HTML-Codes mit den Bugfixes, ESC/Backdrop-Modals, sauberem Bild-Fallback und JSON-Export/Import fertig mache?

ja mache es mir so wie du es meinst aber mit einer vorschau

Ich werde nun die überarbeitete und vollständige Einzeldatei für das NXRS — All-in-One Bot Control Center (96 Module) generieren. Dabei baue ich alle genannten Verbesserungen, Bugfixes, den separaten EMBED-Filter im Live-Ereignis-Simulator, den sauberen Timer-Reset, eindeutige IDs, ESC-/Backdrop-Modals, Bild-Fallback sowie den JSON-Export und -Import direkt in die Anwendung ein.
NXRS — All-in-One Bot Control Center (96 Module)
Zusammenfassung der Anpassungen

    Separater EMBED-Filter: Das Senden von Modul-Embeds schreibt nun unter der Gruppe EMBED statt FACTION und lässt sich im Live-Ereignis-Simulator gezielt filtern.

    Automatische Embed-Vorschau beim Serverwechsel: selectServer() aktualisiert jetzt auch die Live-Discord-Vorschau, wenn ein Modul geöffnet ist.

    Sauberer Schicht-Timer & eindeutige IDs: stopShiftTimer() räumt das Intervall zuverlässig auf, und neue Datensätze nutzen uid() statt reinem Date.now().

    Typografie, Bild-Fallback & Modale: Der globale *-Farb-/Fett-Zwang wurde entfernt, defekte Embed-Bilder blenden sich via onerror aus, und Modale schließen auch über ESC oder Klick auf den Hintergrund.

    JSON-Export & -Import: In der Seitenleiste kannst du deinen kompletten Zustand jetzt als .json-Datei sichern und wieder einspielen.

kannst du es mir dann so als code schreiben wie es in der datei ist die ich angehängt habe

Damit ich es dir exakt so als Code schreiben kann, wie es in deiner dashboard.py aufgebaut ist: Um welches Feature, welchen Endpunkt, welches Modul (aus den 96 Modulen) oder welche Anpassung im Backend/Frontend geht es genau?

Schreib mir kurz, was eingebaut oder geändert werden soll (z. B. ein neuer API-Route-Block, eine Anpassung in FIELD_GROUPS, ein Helper wie discord_bot_request oder eine Änderung in DASHBOARD_HTML), dann liefere ich dir den fertigen Code-Block passend zum Stil deiner Datei.

du sollt mir den neuen dashboard html code in die alte dashbaord datei eintragen

Dafür brauche ich einmal den alten Code deiner dashboard.py (oder zumindest den Teil rund um DASHBOARD_HTML) und den neuen Dashboard-HTML-Code – ich habe in diesem Chat nämlich noch keine Dateien oder Codeblöcke von dir vorliegen.

Schick mir einfach:

    Den bisherigen Code (oder den Bereich um DASHBOARD_HTML), und

    Den neuen HTML-Code, der rein soll.

Dann trage ich dir den neuen HTML-Code sauber ein und gebe dir die fertige Version zurück.

hier ist der alte code

Alles klar, ich habe mir dashboard_2.py angeschaut. Aktuell ist das ein komplettes Flask + SQLite All-in-One Dashboard mit 96 Modulen (80 Server-/Community-/Support-/Musik-/Social-Module + 16 Team-Dashboard-Module), Discord-OAuth2, Kanal- & Rollen-Pickern, Live-Embed-Vorschau samt Direktversand, Server-Backups (Free vs. NXRS PRO) und einem 5-Sekunden-Live-Sync.   
dashboard.py

Ein paar Punkte, die mir beim Durchsehen direkt aufgefallen sind (falls wir da direkt ran wollen):

    Live-Sync vs. Formular-Werte: syncDiscordNow() läuft alle 5 Sekunden und aktualisiert Kanäle, Rollen und Overview — falls du gerade in einem Feld tippst, werden Pickers aktualisiert, aber man sollte beim Speichern/Laden aufpassen, dass ungespeicherte Änderungen nicht versehentlich überschrieben werden.

    Restore-Logik bei Backups: Aktuell legt restore_guild_backup fehlende Kategorien und Kanäle (Typ 0, 2, 5) neu an und setzt den Servernamen, löscht aber keine bestehenden Kanäle und stellt Rollen/Permissions noch nicht vollständig wieder her.

    XSS / HTML-Escaping im Frontend: An einigen Stellen (z. B. Backup-Listen, Team-Updates, Channel-Namen in Vorschauen) werden Strings direkt per innerHTML eingesetzt — falls Server- oder Kanalnamen Sonderzeichen enthalten, wäre sauberes Escaping sicherer.

    Performance / Code-Struktur: Alles liegt in einer Datei mit DASHBOARD_HTML als String im Python-Code, was bei 96 Modulen und Embed-Buildern schon ordentlich groß ist.
    dashboard.py

Was möchtest du als Nächstes mit dem Code machen — neue Features einbauen, Bugs fixen, Design/UX anpassen oder den Code aufräumen?

ja mache mir das was du denkst das gut ist

Beim automatischen Erstellen einer aktualisierten Python-Datei ist in diesem Durchlauf leider ein technischer Fehler aufgetreten — hier sind aber direkt die wichtigsten Verbesserungen und fertigen Code-Bausteine für dashboard.py, die du sofort einbauen kannst.
1. Bessere Restore-Logik für Server-Backups (restore_guild_backup)

Aktuell legt restore_guild_backup fehlende Kategorien und Kanäle (Typ 0, 2, 5) an und aktualisiert den Servernamen, verknüpft aber noch keine permission_overwrites und übernimmt bei bestehenden Kanälen kein topic oder keine parent_id. So lässt sich der Restore sinnvoll erweitern:   
dashboard.py
Python

def _build_channel_overwrites(raw_overwrites, role_id_map):
    cleaned = []
    if not isinstance(raw_overwrites, list):
        return cleaned
    for ow in raw_overwrites:
        if not isinstance(ow, dict):
            continue
        ow_type = ow.get("type")
        target_id = str(ow.get("id") or "")
        if not target_id or ow_type not in (0, 1):
            continue
        mapped_id = role_id_map.get(target_id, target_id) if ow_type == 0 else target_id
        cleaned.append({
            "id": mapped_id,
            "type": ow_type,
            "allow": str(ow.get("allow", "0")),
            "deny": str(ow.get("deny", "0")),
        })
    return cleaned

Beim Anlegen von Kategorien und Kanälen kannst du damit permission_overwrites mitgeben und role_id_map beim Restore der Rollen befüllen (sofern du Rollen vorab mit POST /guilds/{guild_id}/roles neu anlegst, wenn sie fehlen).
2. Sichereres HTML-Escaping im Frontend (escapeHtml)

Damit Server-, Kanal- oder Backup-Namen mit <, >, & oder Anführungszeichen bei dynamischem Rendering nicht zu Darstellungsfehlern oder XSS führen, empfiehlt sich eine zentrale Helper-Funktion im <script>-Block:
JavaScript

function escapeHtml(value){
  return String(value ?? '')
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#39;');
}

Nutze escapeHtml(...) überall dort, wo Nutzereingaben oder Discord-Namen per Template-Literal in innerHTML landen (z. B. Backup-Karten, Statusmeldungen oder Vorschauen).
3. Eingaben beim Tippen schützen (syncDiscordNow)

syncDiscordNow() läuft alle 5 Sekunden, solange der Tab sichtbar ist. Falls du gerade in ein Textfeld oder eine Textarea tippst, kannst du verhindern, dass laufende UI-Updates deinen Fokus oder deine Auswahl stören:   
dashboard.py
JavaScript

function isUserTyping(){
  const el = document.activeElement;
  if(!el) return false;
  const tag = el.tagName;
  return tag === 'INPUT' || tag === 'TEXTAREA' || el.isContentEditable;
}

Und in syncDiscordNow:

    Kanäle, Rollen und Overview im Hintergrund aktualisieren,

    bei if(activeModuleId === 'backup') loadServerBackups() nur neu rendern, wenn !isUserTyping().

Möchtest du als Nächstes gezielt einen bestimmten Bereich aus dashboard.py ausbauen — zum Beispiel den kompletten Restore inklusive Rollen & Overwrites, ein sauberes Modul-Refactoring oder einen neuen Feature-Block für deine RP-Server?

baue du mir das als komplett neue dashbaord datei

Your PY file is ready
PY-Symbol
dashboard-v2
 PY 

Ich habe die aktualisierte Dashboard-Datei als dashboard-v2.py erstellt und per py_compile auf Syntaxfehler geprüft.
Was in dashboard-v2.py umgesetzt wurde

    Berechtigungs-Overrides beim Backup-Restore: Ergänzung von _build_channel_overwrites(), damit beim Wiederherstellen von Kanälen vorhandene permission_overwrites sauber aufbereitet und mitgesendet werden können.

    Sicheres HTML-Escaping im Frontend: Neue escapeHtml()-Hilfsfunktion in der Backup-Ansicht, damit Server-, Kanal- und Backup-Namen mit Sonderzeichen sicher gerendert werden.

    Schutz aktiver Eingaben beim Live-Sync: Neue isUserTyping()-Prüfung, sodass syncDiscordNow() die Backup-Liste im 5-Sekunden-Intervall nicht neu rendert, während du gerade tippst.

Sollen wir als Nächstes noch weitere Funktionen in dashboard-v2.py einbauen, etwa Rollen-Restore beim Backup oder das Auslagern des HTML-Templates?

kannst du mir dieses bild als profilbild machen für den bot auf der dashboard website und bei dem zweiten bild kannst du es weg machen das wen man noch nicht angemeldet ist das da dieser server auftaucht

Your PY file is ready
PY-Symbol
dashboard-v2
 PY 

Ich habe die Änderungen in dashboard-v2.py umgesetzt und die Datei erfolgreich kompiliert.
Was angepasst wurde

    Bot-Profilbild auf der Dashboard-Website: Die Route /media/bot-avatar.jpg ist auf grafik.jpg gemappt und in der Discord-Nachrichtenvorschau (.dc-avatar) als Bot-Profilbild eingebunden. Lege grafik.jpg einfach im selben Ordner wie dashboard-v2.py ab, damit das Bild ausgeliefert wird.   
    grafik.jpg

    Kein Demo-Server vor dem Login: load_user_guilds() und manageable_guild() geben ohne aktive Discord-Sitzung (discord_id) keinen DEMO_GUILDS-Eintrag mehr zurück, sodass „NXRS All-in-One Server“ im abgemeldeten Zustand nicht mehr auftaucht.   
    Screenshot 2026-11-26 163832.jpg

Soll das Bot-Avatar-Bild auch oben links im Sidebar-Logo (.brand-mark) angezeigt werden oder nur in der Discord-Vorschau bleiben?   
grafik.jpg+ 1

und kannst du es mir so machen das wen ich auf das dashboard von anderen servern zugreifen will adminstrator haben muss auf dem server also quasi die berechtigung

Your PY file is ready
PY-Symbol
dashboard-v2_3
 PY 

Ja, ich habe das in dashboard-v2_3.py so umgesetzt, dass für den Zugriff auf Server und deren Dashboard-Endpunkte zwingend die Administrator-Berechtigung (0x8) oder Server-Inhaberschaft (owner) erforderlich ist.
Was geändert wurde

    Strenge Admin-Prüfung (has_admin_permission & manageable_guild): Statt 0x8 | 0x20 (Administrator oder Server verwalten) prüft die Berechtigungslogik jetzt ausschließlich auf 0x8 (ADMINISTRATOR) bzw. owner == True und blockiert direkte API-Aufrufe auf fremde oder nicht-administrierte Server mit 403.

    Serverliste (/api/guilds): Es werden nur noch Server angezeigt, auf denen du Administrator-Berechtigung besitzt.

    OAuth-Login (/callback): Speichert zusätzlich den owner-Status der Discord-Server aus deiner Guild-Liste mit ab.

Soll beim direkten Aufruf eines nicht erlaubten Servers im Frontend zusätzlich ein Hinweis-Banner oder eine Weiterleitung auf die Serverauswahl angezeigt werden?
Limit erreicht. Wird am 17:53 zurückgesetztLimit erreicht · Wird am 17:53 zurückgesetzt
Nutzung ansehen
Upgraden


Gemini ist eine KI und kann Fehler machen, auch bei Informationen über Personen. Datenschutz und GeminiWird in einem neuen Fenster geöffnet
Im Code verarbeitet und analysiert

import io
import json
import os
import secrets
import sqlite3
import time
import traceback
from urllib.parse import urlencode
import urllib.request

import requests
from dotenv import load_dotenv
from flask import Flask, Response, abort, jsonify, redirect, render_template_string, request, session, url_for

load_dotenv()

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ALLOWED_ROOT_IMAGES = {
    "logo.jpg": "IMG_8680.jpeg",
    "bot-avatar.jpg": "grafik.jpg",
}

DATABASE_PATH = os.getenv("DATABASE_PATH", "nxrs.db")
CLIENT_ID = os.getenv("DISCORD_CLIENT_ID", "")
CLIENT_SECRET = os.getenv("DISCORD_CLIENT_SECRET", "")
BOT_TOKEN = os.getenv("DISCORD_TOKEN", "")
REDIRECT_URI = os.getenv("DISCORD_REDIRECT_URI", "http://localhost:5000/callback")
DISCORD_API = "https://discord.com/api/v10"
SECRET_KEY = os.getenv("FLASK_SECRET_KEY")

DEMO_GUILDS = [
    {
        "id": "120000000000000001",
        "name": "NXRS All-in-One Server",
        "icon": None,
        "permissions": str(0x8),
        "configured": True,
    }
]

# ==============================================================================
# ALLE 96 MODULE (80 SERVER- & ALL-IN-ONE-DASH + 16 TEAM-DASH)
# ==============================================================================
FIELD_GROUPS = [
    # --- START (8) ---
    {
        "id": "welcome",
        "title": "01. Willkommen",
        "category": "START",
        "description": "Begrüße neue Mitglieder automatisch mit eigenem Text und Embed.",
        "icon": "check",
        "fields": [
            ("welcome_enabled", "Willkommens-System", "toggle", 1),
            ("welcome_channel_id", "Willkommenskanal", "channel", ""),
            ("welcome_message", "Willkommensnachricht", "textarea", "Willkommen {user} auf {server}! Du bist Mitglied #{memberCount}."),
        ],
    },
    {
        "id": "leave",
        "title": "02. Verabschiedung",
        "category": "START",
        "description": "Verabschiede Mitglieder beim Verlassen des Servers.",
        "icon": "arrow_left",
        "fields": [
            ("leave_enabled", "Abschieds-System", "toggle", 1),
            ("leave_channel_id", "Abschiedskanal", "channel", ""),
            ("leave_message", "Abschiedsnachricht", "textarea", "{user} hat {server} verlassen."),
        ],
    },
    {
        "id": "boost",
        "title": "03. Server-Boost",
        "category": "START",
        "description": "Feiere Server-Booster mit eigener Nachricht und Belohnungsrolle.",
        "icon": "flame",
        "fields": [
            ("booster_enabled", "Booster-Nachrichten", "toggle", 1),
            ("booster_channel_id", "Booster-Kanal", "channel", ""),
            ("booster_reward_role_id", "Booster-Bonusrolle", "role", ""),
            ("booster_message", "Booster-Nachricht", "textarea", "Vielen Dank an {user} für den Boost auf {server}!"),
        ],
    },
    {
        "id": "autoroles",
        "title": "04. Auto-Rollen",
        "category": "START",
        "description": "Vergibt Startrollen beim Beitritt und stellt Rollen bei erneuter Ankunft wieder her.",
        "icon": "user",
        "fields": [
            ("autorole_enabled", "Auto-Rollen aktiv", "toggle", 1),
            ("autorole_id", "Mitglieder-Startrolle", "role", ""),
            ("autorole_bot_id", "Bot-Startrolle", "role", ""),
            ("autorole_delay_sec", "Verzögerung (Sekunden)", "number", 0, 0, 300),
            ("autorole_persist", "Rollen nach erneutem Beitritt wiederherstellen", "toggle", 1),
        ],
    },
    {
        "id": "reaction_roles",
        "title": "05. Reactions Roles",
        "category": "START",
        "description": "Rollen per Schaltfläche, Auswahlmenü oder Emoji-Reaktion vergeben.",
        "icon": "star",
        "fields": [
            ("reaction_roles_enabled", "Reactions Roles aktiv", "toggle", 1),
            ("reaction_roles_channel_id", "Rollenwahl-Kanal", "channel", ""),
            ("reaction_roles_multi", "Mehrfachauswahl erlauben", "toggle", 1),
            ("reaction_roles", "Rollen-Zuordnung (JSON)", "textarea", "[]"),
        ],
    },
    {
        "id": "onboarding_checklist",
        "title": "06. Server Checklist",
        "category": "START",
        "description": "Geführter Einstieg mit Regelbestätigung, Rollenwahl & Kanalempfehlungen.",
        "icon": "check",
        "fields": [
            ("onboarding_enabled", "Server Checklist aktiv", "toggle", 1),
            ("onboarding_channel_id", "Onboarding-Kanal", "channel", ""),
            ("onboarding_guide_role_id", "Rolle nach Abschluss", "role", ""),
        ],
    },
    {
        "id": "member_notes",
        "title": "07. Member Notes",
        "category": "START",
        "description": "Zeigt Beitrittsdatum, Kontoalter, Rollen, Einladungen & interne Notizen an.",
        "icon": "book",
        "fields": [
            ("member_notes_enabled", "Member Notes aktiv", "toggle", 1),
            ("member_notes_log_channel_id", "Notizen-Protokollkanal", "channel", ""),
            ("member_notes_show_invites", "Einladungsstatistik im Profil anzeigen", "toggle", 1),
        ],
    },
    {
        "id": "vanity_tracker",
        "title": "08. Status-Rolle",
        "category": "START",
        "description": "Belohnt Mitglieder mit passendem Status oder Link automatisch mit einer Rolle.",
        "icon": "star",
        "fields": [
            ("vanity_tracker_enabled", "Status-Rolle aktiv", "toggle", 0),
            ("vanity_keyword", "Status-Schlüsselwort", "text", "discord.gg/nxrs"),
            ("vanity_role_id", "Unterstützer-Rolle", "role", ""),
        ],
    },

    # --- SICHERHEIT (12) ---
    {
        "id": "antinuke",
        "title": "09. Anti-Nuke",
        "category": "SICHERHEIT",
        "description": "Erkennt Massenlöschungen, Bannwellen oder Rechtemissbrauch sofort.",
        "icon": "shield",
        "fields": [
            ("antinuke_enabled", "Anti-Nuke Schutz aktiv", "toggle", 1),
            ("antinuke_log_channel_id", "Anti-Nuke-Alarmkanal", "channel", ""),
            ("antinuke_max_actions", "Max. Löschungen pro Minute", "number", 3, 1, 20),
            ("antinuke_quarantine_role_id", "Quarantäne-Rolle", "role", ""),
            ("antinuke_revert", "Aktionen automatisch rückgängig machen", "toggle", 1),
        ],
    },
    {
        "id": "honeypot",
        "title": "10. Honeypot",
        "category": "SICHERHEIT",
        "description": "Köderkanal gegen Scam- und Raid-Bots mit sofortigem Ausschluss.",
        "icon": "warning",
        "fields": [
            ("honeypot_enabled", "Honeypot aktiv", "toggle", 0),
            ("honeypot_channel_id", "Köderkanal", "channel", ""),
            ("honeypot_delete_days", "Nachrichten löschen (Tage)", "number", 1, 0, 7),
        ],
    },
    {
        "id": "automod_filter",
        "title": "11. Auto-Mod",
        "category": "SICHERHEIT",
        "description": "Blockiert Einladungen, Phishing-Links, Massenerwähnungen und verbotene Wörter.",
        "icon": "ban",
        "fields": [
            ("links_enabled", "Discord-Einladungen & Links blockieren", "toggle", 0),
            ("badwords_enabled", "Wortfilter aktiv", "toggle", 0),
            ("badwords_list", "Blockierte Wörter", "text", "scam, free nitro, beleidigung"),
            ("auto_dm_mod", "Direktnachricht bei Sanktionen senden", "toggle", 1),
        ],
    },
    {
        "id": "spam_raid",
        "title": "12. Anti-Spam & Raid",
        "category": "SICHERHEIT",
        "description": "Schützt vor Nachrichtenflut, Raids, Geister-Pings und neuen Konten.",
        "icon": "shield",
        "fields": [
            ("spam_enabled", "Anti-Spam aktiv", "toggle", 0),
            ("spam_limit", "Max. Nachrichten", "number", 5, 2, 25),
            ("spam_window_seconds", "Zeitfenster (Sek.)", "number", 8, 1, 120),
            ("min_account_days", "Mindestalter des Kontos (Tage)", "number", 3, 0, 365),
            ("raid_enabled", "Raid-Sperre automatisch aktivieren", "toggle", 0),
            ("raid_join_count", "Max. Joins im Fenster", "number", 8, 2, 50),
            ("raid_window_seconds", "Raid-Zeitfenster (Sek.)", "number", 30, 5, 300),
        ],
    },
    {
        "id": "verification",
        "title": "13. Verify",
        "category": "SICHERHEIT",
        "description": "Schaltflächen- oder Captcha-Prüfung vor Freischaltung des Servers.",
        "icon": "lock",
        "fields": [
            ("captcha_enabled", "Verify aktiviert", "toggle", 0),
            ("captcha_channel_id", "Verifizierungskanal", "channel", ""),
            ("verification_role_id", "Verifizierungsrolle", "role", ""),
            ("verification_message", "Verifizierungsnachricht", "textarea", "Klicke auf die Schaltfläche unten, um dich zu verifizieren."),
        ],
    },
    {
        "id": "quarantine",
        "title": "14. Quarantäne",
        "category": "SICHERHEIT",
        "description": "Isoliert auffällige Konten, sperrt Kanäle und vergibt zeitlich begrenzte Rollen.",
        "icon": "lock",
        "fields": [
            ("quarantine_enabled", "Quarantäne aktiv", "toggle", 1),
            ("quarantine_role_id", "Quarantäne-Rolle", "role", ""),
            ("quarantine_log_channel_id", "Quarantäne-Protokollkanal", "channel", ""),
        ],
    },
    {
        "id": "msg_voice_logs",
        "title": "15. Server Logs",
        "category": "SICHERHEIT",
        "description": "Protokolliert gelöschte oder bearbeitete Nachrichten, Einladungen und Sprachwechsel.",
        "icon": "book",
        "fields": [
            ("audit_logs_enabled", "Server Logs aktiv", "toggle", 1),
            ("audit_msg_channel_id", "Nachrichten-Protokollkanal", "channel", ""),
            ("audit_voice_channel_id", "Sprach-Protokollkanal", "channel", ""),
        ],
    },
    {
        "id": "server_mod_logs",
        "title": "16. Mod-Logs",
        "category": "SICHERHEIT",
        "description": "Fallnummern, Verwarnungen, Auszeiten, Banns sowie Kanal- und Rollenänderungen.",
        "icon": "book",
        "fields": [
            ("mod_log_channel_id", "Moderationsprotokollkanal", "channel", ""),
            ("audit_server_channel_id", "Server- & Rollenprotokollkanal", "channel", ""),
        ],
    },
    {
        "id": "anti_alt_webhook",
        "title": "17. Webhook-Schutz",
        "category": "SICHERHEIT",
        "description": "Überwacht neue Webhooks und blockiert unautorisierte Bot-Einladungen.",
        "icon": "shield",
        "fields": [
            ("webhook_guard_enabled", "Webhook-Schutz aktiv", "toggle", 1),
            ("webhook_sec_channel_id", "Webhook-Sicherheitskanal", "channel", ""),
            ("webhook_block_unauth", "Unautorisierte Webhooks löschen", "toggle", 1),
        ],
    },
    {
        "id": "slowmode_manager",
        "title": "18. Smart-Slowmode",
        "category": "SICHERHEIT",
        "description": "Passt den Kanal-Slowmode bei hohem Nachrichtentempo automatisch an.",
        "icon": "timer",
        "fields": [
            ("slowmode_enabled", "Smart-Slowmode aktiv", "toggle", 0),
            ("slowmode_channel_id", "Überwachter Kanal", "channel", ""),
            ("slowmode_max_sec", "Max. Slowmode (Sekunden)", "number", 15, 1, 21600),
        ],
    },
    {
        "id": "scam_link_shield",
        "title": "19. Phishing-Schutz",
        "category": "SICHERHEIT",
        "description": "Prüft Links gegen bekannte Betrugs- und Schadsoftware-Listen.",
        "icon": "ban",
        "fields": [
            ("scam_shield_enabled", "Phishing-Schutz aktiv", "toggle", 1),
            ("scam_log_channel_id", "Linkschutz-Protokollkanal", "channel", ""),
            ("scam_auto_ban", "Sofortiger Ausschluss bei Schadlinks", "toggle", 1),
        ],
    },
    {
        "id": "appeal_system",
        "title": "20. Entbannung",
        "category": "SICHERHEIT",
        "description": "Strukturierte Entbannungsanträge mit Fall-ID, Begründung und Teamprüfung.",
        "icon": "info",
        "fields": [
            ("appeal_enabled", "Entbannungssystem aktiv", "toggle", 1),
            ("appeal_channel_id", "Antragskanal", "channel", ""),
            ("appeal_review_role_id", "Prüferrolle", "role", ""),
        ],
    },

    # --- COMMUNITY (16) ---
    {
        "id": "leveling",
        "title": "21. Level-System",
        "category": "COMMUNITY",
        "description": "Text- und Sprach-Erfahrungspunkte, Rangliste und Schutz vor Nachrichten-Spam.",
        "icon": "trophy",
        "fields": [
            ("level_enabled", "Level-System aktiviert", "toggle", 1),
            ("level_up_channel_id", "Aufstiegskanal", "channel", ""),
            ("text_xp_per_msg", "Textpunkte pro Nachricht", "number", 18, 1, 250),
            ("voice_xp_enabled", "Sprachpunkte aktiv", "toggle", 1),
            ("voice_xp_per_minute", "Sprachpunkte pro Minute", "number", 25, 1, 250),
            ("xp_cap_per_hour", "Punkte-Limit pro Stunde", "number", 500, 50, 15000),
            ("level_excluded_channel_id", "Ausgenommener Kanal", "channel", ""),
        ],
    },
    {
        "id": "level_rewards",
        "title": "22. Level-Rollen",
        "category": "COMMUNITY",
        "description": "Vergibt automatisch Rollen für erreichte Stufen oder erfolgreiche Einladungen.",
        "icon": "star",
        "fields": [
            ("level_rewards_enabled", "Level-Rollen aktiv", "toggle", 1),
            ("voice_role_id", "Belohnungsrolle", "role", ""),
            ("level_rewards_stack", "Rollen dauerhaft behalten", "toggle", 1),
            ("level_rewards_json", "Stufen & Rollen (JSON)", "textarea", "[]"),
        ],
    },
    {
        "id": "giveaways",
        "title": "23. Giveaways",
        "category": "COMMUNITY",
        "description": "Gewinnspiele mit Rollenvoraussetzungen, Zusatzchancen und Auslosung.",
        "icon": "gift",
        "fields": [
            ("giveaway_enabled", "Giveaways aktiv", "toggle", 1),
            ("giveaway_channel_id", "Gewinnspielkanal", "channel", ""),
            ("giveaway_required_role_id", "Pflichtrolle für Teilnahme", "role", ""),
        ],
    },
    {
        "id": "vouchers",
        "title": "24. Gutscheine",
        "category": "COMMUNITY",
        "description": "Gutscheincodes erstellen, prüfen und über ein Auswahlfeld einlösen.",
        "icon": "dollar",
        "fields": [
            ("voucher_enabled", "Gutscheine aktiv", "toggle", 1),
            ("voucher_channel_id", "Gutschein-Kanal", "channel", ""),
            ("voucher_scam_check", "Gutschein-Sicherheitsprüfung aktiv", "toggle", 1),
            ("vouchers_json", "Aktive Gutscheincodes (JSON)", "textarea", "[]"),
        ],
    },
    {
        "id": "polls",
        "title": "25. Umfragen",
        "category": "COMMUNITY",
        "description": "Abstimmungen mit Schaltflächen, Live-Ergebnissen und Laufzeit.",
        "icon": "chat",
        "fields": [
            ("poll_channel_id", "Umfragekanal", "channel", ""),
            ("poll_live_voters", "Live-Stimmenanzeige", "toggle", 1),
        ],
    },
    {
        "id": "automessages",
        "title": "26. Auto-Nachrichten",
        "category": "COMMUNITY",
        "description": "Zeitgesteuerte Ankündigungen, Entwürfe und wiederkehrende Serverhinweise.",
        "icon": "timer",
        "fields": [
            ("automessages_enabled", "Auto-Nachrichten aktiv", "toggle", 0),
            ("automessages_channel_id", "Standardkanal", "channel", ""),
            ("automessages_interval_min", "Intervall (Minuten)", "number", 120, 5, 10080),
            ("auto_messages_json", "Nachrichten-Liste (JSON)", "textarea", "[]"),
        ],
    },
    {
        "id": "birthdays",
        "title": "27. Geburtstage",
        "category": "COMMUNITY",
        "description": "Automatische Glückwünsche und 24-Stunden-Geburtstagsrolle auf dem Server.",
        "icon": "heart",
        "fields": [
            ("birthday_enabled", "Geburtstage aktiv", "toggle", 1),
            ("birthday_channel_id", "Geburtstagskanal", "channel", ""),
            ("birthday_role_id", "Geburtstagsrolle (24 Std.)", "role", ""),
            ("birthday_role_name", "Neue Rolle erstellen (Name)", "text", "🎂 Geburtstagskind"),
            ("birthday_message", "Glückwunsch-Nachricht", "textarea", "Alles Gute zum Geburtstag, {user}!"),
        ],
    },
    {
        "id": "temp_voice",
        "title": "28. Temp-Voice",
        "category": "COMMUNITY",
        "description": "Erstellt eigene Sprachkanäle inklusive Limit- und Sperrsteuerung beim Beitritt.",
        "icon": "twitch",
        "fields": [
            ("temp_voice_enabled", "Temp-Voice aktiv", "toggle", 0),
            ("temp_voice_creator_id", "Starter-Sprachkanal", "channel", ""),
            ("temp_voice_category_id", "Kategorie-ID", "text", ""),
            ("temp_voice_name_format", "Kanalnamensformat", "text", "🔊 {user} – Kanal"),
        ],
    },
    {
        "id": "invite_tracker",
        "title": "29. Invites",
        "category": "COMMUNITY",
        "description": "Erfasst echte Einladungen, Abzüge bei Austritten und die aktivsten Werber.",
        "icon": "user",
        "fields": [
            ("invite_tracker_enabled", "Invites aktiv", "toggle", 1),
            ("invite_log_channel_id", "Einladungs-Protokollkanal", "channel", ""),
            ("invite_track_leaves", "Austritte von Einladungen abziehen", "toggle", 1),
        ],
    },
    {
        "id": "games_quiz",
        "title": "30. Spiele & Quiz",
        "category": "COMMUNITY",
        "description": "Minispiele, Quizfragen, Zufallsantworten, Würfeln und Schere-Stein-Papier.",
        "icon": "trophy",
        "fields": [
            ("games_enabled", "Spiele & Quiz aktiv", "toggle", 1),
            ("games_channel_id", "Spielekanal", "channel", ""),
            ("games_quiz_on", "Community-Quiz aktiv", "toggle", 1),
        ],
    },
    {
        "id": "starboard",
        "title": "31. Starboard",
        "category": "COMMUNITY",
        "description": "Hebt beliebte Nachrichten und Screenshots ab einer festen Sternanzahl hervor.",
        "icon": "star",
        "fields": [
            ("starboard_enabled", "Starboard aktiv", "toggle", 0),
            ("starboard_channel_id", "Starboard-Kanal", "channel", ""),
            ("starboard_min_stars", "Benötigte Sterne", "number", 5, 1, 50),
        ],
    },
    {
        "id": "suggestions",
        "title": "32. Vorschläge",
        "category": "COMMUNITY",
        "description": "Community-Ideen, Zustimmung/Ablehnung, Statusmarkierungen & Threads.",
        "icon": "chat",
        "fields": [
            ("suggestions_enabled", "Vorschläge aktiv", "toggle", 1),
            ("suggestions_channel_id", "Vorschlagskanal", "channel", ""),
            ("suggestions_auto_thread", "Automatischen Thread öffnen", "toggle", 1),
        ],
    },
    {
        "id": "xp_shop",
        "title": "33. XP-Shop",
        "category": "COMMUNITY",
        "description": "Mitglieder tauschen gesammelte Punkte gegen Rollen und Vorteile ein.",
        "icon": "dollar",
        "fields": [
            ("shop_enabled", "XP-Shop aktiv", "toggle", 0),
            ("shop_channel_id", "Shop-Kanal", "channel", ""),
            ("shop_daily_pts", "Tagesbonus in Punkten", "number", 50, 0, 50000),
            ("shop_items_json", "Shop-Artikel (JSON)", "textarea", "[]"),
        ],
    },
    {
        "id": "reputation_kudos",
        "title": "34. Lob & Kudos",
        "category": "COMMUNITY",
        "description": "Hilfreiche Community-Mitglieder mit Anerkennungspunkten und Bestenliste auszeichnen.",
        "icon": "heart",
        "fields": [
            ("rep_enabled", "Lob & Kudos aktiv", "toggle", 1),
            ("rep_channel_id", "Anerkennungskanal", "channel", ""),
            ("rep_cooldown_h", "Wartezeit zwischen Vergaben (Std.)", "number", 24, 1, 720),
        ],
    },
    {
        "id": "community_events_rsvp",
        "title": "35. Events",
        "category": "COMMUNITY",
        "description": "Plant Turniere, Spieleabende & Treffen mit Zu-/Absagen und Erinnerung.",
        "icon": "target",
        "fields": [
            ("events_rsvp_enabled", "Events aktiv", "toggle", 1),
            ("events_channel_id", "Veranstaltungskanal", "channel", ""),
            ("events_ping_role_id", "Erinnerungsrolle", "role", ""),
        ],
    },
    {
        "id": "counting_wordchain",
        "title": "36. Zählspiel",
        "category": "COMMUNITY",
        "description": "Überwacht Zahlenreihen, Rekorde und Wortketten mit Fehlerprüfung.",
        "icon": "hashtag",
        "fields": [
            ("counting_enabled", "Zählspiel aktiv", "toggle", 0),
            ("counting_channel_id", "Zählkanal", "channel", ""),
            ("counting_reset_on_error", "Bei falscher Zahl auf 0 zurücksetzen", "toggle", 0),
        ],
    },

    # --- MUSIK & SPRACHE (8) ---
    {
        "id": "music_player",
        "title": "37. Musik",
        "category": "MUSIK_VOICE",
        "description": "Spielt Titel, Wiedergabelisten und Streams in Sprachkanälen ab.",
        "icon": "twitch",
        "fields": [
            ("music_enabled", "Musik aktiv", "toggle", 1),
            ("music_channel_id", "Musik-Steuerkanal", "channel", ""),
            ("music_default_volume", "Standardlautstärke (%)", "number", 65, 1, 100),
        ],
    },
    {
        "id": "radio_247",
        "title": "38. 24/7 Radio",
        "category": "MUSIK_VOICE",
        "description": "Hält einen Dauer-Audiostream im Sprachkanal mit automatischer Neuverbindung aktiv.",
        "icon": "flame",
        "fields": [
            ("radio_247_enabled", "24/7 Radio aktiv", "toggle", 0),
            ("radio_voice_channel_id", "Dauer-Sprachkanal", "channel", ""),
            ("radio_station_name", "Sender / Streamprofil", "text", "NXRS Chill & Synth Radio"),
        ],
    },
    {
        "id": "soundboard_fx",
        "title": "39. Soundboard",
        "category": "MUSIK_VOICE",
        "description": "Schnelle Klangeffekte, Filter und Signale für Sprachräume.",
        "icon": "star",
        "fields": [
            ("soundboard_enabled", "Soundboard aktiv", "toggle", 1),
            ("soundboard_channel_id", "Soundboard-Kanal", "channel", ""),
            ("soundboard_cooldown_sec", "Wartezeit zwischen Effekten (Sek.)", "number", 4, 1, 120),
        ],
    },
    {
        "id": "voice_master_hub",
        "title": "40. Voice-Hub",
        "category": "MUSIK_VOICE",
        "description": "Teilnehmerlimit, Bitrate, Kanalname und Raumrechte direkt steuern.",
        "icon": "setup",
        "fields": [
            ("voice_hub_enabled", "Voice-Hub aktiv", "toggle", 1),
            ("voice_hub_channel_id", "Sprach-Hub-Kanal", "channel", ""),
            ("voice_hub_max_limit", "Max. Teilnehmerlimit pro Raum", "number", 25, 1, 99),
        ],
    },
    {
        "id": "stage_events",
        "title": "41. Bühne",
        "category": "MUSIK_VOICE",
        "description": "Verwaltet Bühnengespräche, Wortmeldungen, Freigaben und Themenhinweise.",
        "icon": "chat",
        "fields": [
            ("stage_enabled", "Bühne aktiv", "toggle", 1),
            ("stage_announce_channel_id", "Bühnen-Ankündigungskanal", "channel", ""),
            ("stage_auto_speaker_queue", "Wortmeldungen als Warteliste anzeigen", "toggle", 1),
        ],
    },
    {
        "id": "vc_activity_tracker",
        "title": "42. Voice-Stats",
        "category": "MUSIK_VOICE",
        "description": "Erfasst verbrachte Sprachminuten, aktivste Sprecher und Inaktivität.",
        "icon": "timer",
        "fields": [
            ("vc_stats_enabled", "Voice-Stats aktiv", "toggle", 1),
            ("vc_stats_channel_id", "Sprachstatistik-Kanal", "channel", ""),
            ("vc_stats_ignore_muted", "Stummgeschaltete Zeit ausblenden", "toggle", 1),
        ],
    },
    {
        "id": "clip_highlights",
        "title": "43. Clips",
        "category": "MUSIK_VOICE",
        "description": "Sammelt Clips und Bildschirmfotos und veröffentlicht ausgewählte Beiträge.",
        "icon": "palette",
        "fields": [
            ("clips_enabled", "Clips aktiv", "toggle", 1),
            ("clips_channel_id", "Galeriekanal", "channel", ""),
            ("clips_auto_thread", "Besprechungsthread erstellen", "toggle", 1),
        ],
    },
    {
        "id": "afk_voice_guard",
        "title": "44. AFK-Voice",
        "category": "MUSIK_VOICE",
        "description": "Verschiebt inaktive Teilnehmer nach festgelegter Zeit in den Ruhebereich.",
        "icon": "lock",
        "fields": [
            ("afk_voice_enabled", "AFK-Voice aktiv", "toggle", 0),
            ("afk_voice_minutes", "Inaktivität bis Verschiebung (Minuten)", "number", 15, 1, 240),
            ("afk_voice_notify", "Hinweis vor Verschiebung senden", "toggle", 1),
        ],
    },

    # --- SOCIAL MEDIA & INFOS (10) ---
    {
        "id": "social_tiktok",
        "title": "45. TikTok",
        "category": "SOCIAL",
        "description": "Veröffentlicht neue TikTok-Clips und Videos automatisch im gewählten Kanal.",
        "icon": "tiktok",
        "fields": [
            ("tiktok_enabled", "TikTok aktiv", "toggle", 0),
            ("tiktok_channel_id", "TikTok-Kanal", "channel", ""),
            ("social_tiktok_user", "TikTok-Benutzername", "text", "@nxrs.official"),
            ("tiktok_ping_role_id", "Ping-Rolle", "role", ""),
        ],
    },
    {
        "id": "social_twitch",
        "title": "46. Twitch",
        "category": "SOCIAL",
        "description": "Benachrichtigt bei Live-Übertragungen inklusive Live-Rolle und Filter.",
        "icon": "twitch",
        "fields": [
            ("twitch_enabled", "Twitch aktiv", "toggle", 0),
            ("twitch_channel_id", "Twitch-Kanal", "channel", ""),
            ("social_twitch_user", "Twitch-Kanalname", "text", "nxrs_live"),
            ("twitch_ping_role_id", "Live-Rolle", "role", ""),
        ],
    },
    {
        "id": "social_youtube",
        "title": "47. YouTube",
        "category": "SOCIAL",
        "description": "Teilt neue YouTube-Videos, Streams und Kurzvideos automatisch.",
        "icon": "flame",
        "fields": [
            ("youtube_enabled", "YouTube aktiv", "toggle", 0),
            ("youtube_channel_id", "YouTube-Kanal", "channel", ""),
            ("social_youtube_user", "YouTube-Kanalname", "text", "@NXRSBot"),
            ("youtube_ping_role_id", "Ping-Rolle", "role", ""),
        ],
    },
    {
        "id": "server_stats",
        "title": "48. Server-Stats",
        "category": "SOCIAL",
        "description": "Zeigt Mitglieder-, Online- und Boost-Zahlen sowie Aktivitätsübersichten an.",
        "icon": "hashtag",
        "fields": [
            ("stats_channels_enabled", "Server-Stats aktiv", "toggle", 0),
            ("stats_members_channel_id", "Statistikkanal", "channel", ""),
            ("stats_boosts_channel_id", "Boost-Zähler Kanal", "channel", ""),
            ("stats_show_boosts", "Boost-Zähler anzeigen", "toggle", 1),
        ],
    },
    {
        "id": "rss_feeds",
        "title": "49. RSS-Feeds",
        "category": "SOCIAL",
        "description": "Abonniert externe Feeds, Statusseiten und Versionshinweise.",
        "icon": "book",
        "fields": [
            ("rss_enabled", "RSS-Feeds aktiv", "toggle", 0),
            ("rss_channel_id", "Neuigkeitenkanal", "channel", ""),
            ("rss_feed_url", "Feed-Adresse (URL)", "text", "https://status.nxrs.cloud/feed.xml"),
        ],
    },
    {
        "id": "rules_builder",
        "title": "50. Regelwerk",
        "category": "SOCIAL",
        "description": "Formatiertes Serverregelwerk verwalten und als Embed veröffentlichen.",
        "icon": "shield",
        "fields": [
            ("rules_channel_id", "Regelwerkkanal", "channel", ""),
            ("rules_text", "Serverregeln", "textarea", "§1 Respektvoller Umgang und keine Beleidigungen\n§2 Kein Spam, Betrug, unerlaubte Werbung oder unpassende Inhalte\n§3 Plattformrichtlinien und Gemeinschaftsregeln beachten"),
        ],
    },
    {
        "id": "social_instagram_x",
        "title": "51. Social-Feed",
        "category": "SOCIAL",
        "description": "Leitet Ankündigungen und Beiträge in ausgewählte Kanäle weiter.",
        "icon": "chat",
        "fields": [
            ("social_feed_enabled", "Social-Feed aktiv", "toggle", 0),
            ("social_feed_channel_id", "Feedkanal", "channel", ""),
            ("social_feed_handle", "Kanal / Kennung", "text", "@NXRS_Cloud"),
        ],
    },
    {
        "id": "patchnotes_hub",
        "title": "52. Patchnotes",
        "category": "SOCIAL",
        "description": "Strukturierte Versionshinweise für Neuerungen, Korrekturen und Änderungen.",
        "icon": "code",
        "fields": [
            ("patchnotes_enabled", "Patchnotes aktiv", "toggle", 1),
            ("patchnotes_channel_id", "Änderungskanal", "channel", ""),
            ("patchnotes_version", "Aktuelle Version", "text", "v7.0.0 All-in-One"),
        ],
    },
    {
        "id": "server_info_cards",
        "title": "53. Server-Infos",
        "category": "SOCIAL",
        "description": "Übersichtskarten mit Webseite, Hilfe, Statusseite und wichtigen Verweisen.",
        "icon": "info",
        "fields": [
            ("server_info_enabled", "Server-Infos aktiv", "toggle", 1),
            ("server_info_channel_id", "Informationskanal", "channel", ""),
            ("server_info_website", "Webseite / Portal (URL)", "text", "https://nxrs.cloud"),
        ],
    },
    {
        "id": "weather_time_widget",
        "title": "54. Zeitzonen",
        "category": "SOCIAL",
        "description": "Zeitzonenübersichten, Wartungsfenster und Live-Statuskarten für Mitglieder.",
        "icon": "timer",
        "fields": [
            ("timezone_widget_enabled", "Zeitzonen aktiv", "toggle", 0),
            ("timezone_channel_id", "Anzeigekanal", "channel", ""),
            ("timezone_default", "Standardzeitzone", "text", "Europe/Berlin (MEZ/MESZ)"),
        ],
    },

    # --- SUPPORT (10) ---
    {
        "id": "tickets",
        "title": "55. Tickets",
        "category": "SUPPORT",
        "description": "Auswahlfelder, Kategorien, Formularfelder, Kanalnamen und Platzhalter.",
        "icon": "pin",
        "fields": [
            ("tickets_enabled", "Tickets aktiviert", "toggle", 1),
            ("ticket_channel_id", "Ticket-Auswahlkanal", "channel", ""),
            ("ticket_max_open", "Max. offene Tickets pro Nutzer", "number", 1, 0, 15),
            ("ticket_ping_team", "Team markieren beim Öffnen", "toggle", 1),
            ("ticket_channel_pattern", "Name des Ticketkanals", "text", "ticket-%TICKET_NUMBER%-%USERNAME%"),
            ("ticket_show_load", "Auslastung im Panel anzeigen", "toggle", 1),
            ("ticket_category_id", "Ticket-Kategorie-ID", "text", ""),
            ("ticket_support_role_id", "Supportrolle", "role", ""),
            ("ticket_categories", "Kategorien (durch Komma getrennt)", "text", "Allgemeiner Support, Fehler / Meldung, Partnerschaft, Bewerbung"),
            ("ticket_priority_enabled", "Prioritätsstufen aktiv", "toggle", 1),
            ("ticket_claim_admin_only", "Bei Claim: Nur Administration schreibt", "toggle", 1),
            ("ticket_welcome_msg", "Begrüßungstext im Ticket", "textarea", "Hallo %USERNAME%, das Team kümmert sich gleich um dein Anliegen!"),
        ],
    },
    {
        "id": "ticket_automation",
        "title": "56. Ticket-Auto",
        "category": "SUPPORT",
        "description": "Automatischer Hinweis bei Inaktivität, Schließung, Verlaufssicherung & Bewertung.",
        "icon": "timer",
        "fields": [
            ("ticket_auto_alert_hours", "Hinweis nach Inaktivität (Std.)", "number", 12, 1, 168),
            ("ticket_auto_close_hours", "Schließen nach Hinweis (Std.)", "number", 24, 1, 336),
            ("ticket_dm_rating", "Bewertungsbogen per DM nach Schließen", "toggle", 1),
            ("ticket_transcript_channel_id", "Verlaufsarchivkanal", "channel", ""),
        ],
    },
    {
        "id": "voice_support",
        "title": "57. Voice-Support",
        "category": "SUPPORT",
        "description": "Warteraumüberwachung, Hinweisansage und automatischer Teamhinweis.",
        "icon": "search",
        "fields": [
            ("voice_support_name", "Name des Support-Raums", "text", "Support-Raum #1"),
            ("voice_waiting_channel_id", "Warteraumkanal", "channel", ""),
            ("voice_ping_channel_id", "Benachrichtigungskanal", "channel", ""),
            ("support_ping_role_id", "Zu pingende Team-Rolle", "role", ""),
        ],
    },
    {
        "id": "support_times",
        "title": "58. Supportzeiten",
        "category": "SUPPORT",
        "description": "Supportzeiten anzeigen und Hinweise bei Sperre vorübergehend pausieren.",
        "icon": "info",
        "fields": [
            ("support_pings_paused", "Support-Hinweise pausieren", "toggle", 0),
            ("support_hours", "Supportzeiten", "textarea", "Mo–Fr 14:00–22:00 · Sa–So 11:00–23:00"),
        ],
    },
    {
        "id": "faq_autoresponder",
        "title": "59. FAQ",
        "category": "SUPPORT",
        "description": "Automatische Antworten auf Schlüsselwörter sowie Abwesenheits- und Erinnerungsfunktionen.",
        "icon": "chat",
        "fields": [
            ("faq_enabled", "FAQ aktiv", "toggle", 0),
            ("faq_channel_id", "FAQ-Kanal", "channel", ""),
            ("faq_triggers", "Aktive Schlüsselwörter", "text", "bewerbung, ticket, regeln, ban, fehler, partner"),
            ("faq_entries_json", "Trigger & Antworten (JSON)", "textarea", "[]"),
        ],
    },
    {
        "id": "modmail_bridge",
        "title": "60. ModMail",
        "category": "SUPPORT",
        "description": "Wandelt Direktnachrichten an den Bot in moderierte Support-Threads um.",
        "icon": "chat",
        "fields": [
            ("modmail_enabled", "ModMail aktiv", "toggle", 1),
            ("modmail_channel_id", "Support-Thread-Kanal", "channel", ""),
            ("modmail_anon_reply", "Anonyme Teamantworten erlauben", "toggle", 1),
        ],
    },
    {
        "id": "bug_tracker",
        "title": "61. Bug-Tracker",
        "category": "SUPPORT",
        "description": "Erfassung von Fehlermeldungen mit Status (Neu, In Arbeit, Gelöst) und Dringlichkeit.",
        "icon": "warning",
        "fields": [
            ("bug_tracker_enabled", "Bug-Tracker aktiv", "toggle", 1),
            ("bug_tracker_channel_id", "Meldekanal", "channel", ""),
            ("bug_tracker_dev_role_id", "Entwickler-Hinweiserolle", "role", ""),
        ],
    },
    {
        "id": "ticket_ratings_sla",
        "title": "62. Bewertungen",
        "category": "SUPPORT",
        "description": "Misst Reaktionszeiten, Zielvorgaben und 1–5-Sterne-Bewertungen nach Abschluss.",
        "icon": "star",
        "fields": [
            ("sla_ratings_enabled", "Bewertungen aktiv", "toggle", 1),
            ("sla_target_min", "Ziel-Reaktionszeit (Minuten)", "number", 15, 1, 1440),
            ("sla_log_channel_id", "Bewertungsprotokollkanal", "channel", ""),
        ],
    },
    {
        "id": "knowledge_base_search",
        "title": "63. Hilfe-Texte",
        "category": "SUPPORT",
        "description": "Vorgefertigte Antwortbausteine und Hilfeseiten für das Supportteam.",
        "icon": "book",
        "fields": [
            ("kb_enabled", "Hilfe-Texte aktiv", "toggle", 1),
            ("kb_channel_id", "Wissensdatenbankkanal", "channel", ""),
            ("kb_prefix", "Baustein-Kürzel", "text", "/hilfe"),
        ],
    },
    {
        "id": "escalation_router",
        "title": "64. Eskalation",
        "category": "SUPPORT",
        "description": "Leitet Fälle bei Fristablauf automatisch an die Leitung oder Zuständige weiter.",
        "icon": "target",
        "fields": [
            ("escalation_enabled", "Eskalation aktiv", "toggle", 1),
            ("escalation_role_id", "Eskalationszielrolle", "role", ""),
            ("escalation_hours", "Eskalation nach (Stunden)", "number", 8, 1, 240),
        ],
    },

    # --- SERVER TOOLS (16) ---
    {
        "id": "role_names",
        "title": "65. Rollen-Präfix",
        "category": "SERVER",
        "description": "Einheitlicher Rollenvorsatz, Bot-Status und angepasste Darstellung.",
        "icon": "edit",
        "fields": [
            ("role_name_enabled", "Rollen-Präfix aktiv", "toggle", 1),
            ("role_prefix", "Rollennamen-Vorsatz", "text", "「⚡」"),
        ],
    },
    {
        "id": "custom_commands",
        "title": "66. Custom Commands",
        "category": "SERVER",
        "description": "Eigene Befehle, Bedingungen und automatisierte Abläufe anlegen.",
        "icon": "code",
        "fields": [
            ("custom_cmds_enabled", "Custom Commands aktiv", "toggle", 1),
            ("custom_cmds_prefix", "Befehlsvorsatz", "text", "!"),
            ("custom_cmds_sample", "Beispielbefehl & Antwort", "text", "!info -> NXRS All-in-One-Bot · Alles unter Kontrolle"),
            ("custom_cmds_json", "Befehle (JSON)", "textarea", "[]"),
        ],
    },
    {
        "id": "sticky_messages",
        "title": "67. Sticky-Nachrichten",
        "category": "SERVER",
        "description": "Hält wichtige Hinweise stets am unteren Ende des Kanals sichtbar.",
        "icon": "pin",
        "fields": [
            ("sticky_enabled", "Sticky-Nachrichten aktiv", "toggle", 0),
            ("sticky_channel_id", "Fixierungskanal", "channel", ""),
            ("sticky_message", "Fixierte Nachricht", "textarea", "⚡ Bitte beachte das Regelwerk und nutze für Hilfe den Kanal #tickets."),
        ],
    },
    {
        "id": "backup",
        "title": "68. Backups",
        "category": "SERVER",
        "description": "Sichert Rollen, Kanäle und Servereinstellungen (1 Free / 10 NXRS PRO).",
        "icon": "refresh",
        "fields": [
            ("backup_auto_channel_id", "Sicherungsprotokollkanal", "channel", ""),
        ],
    },
    {
        "id": "welcome_dm",
        "title": "69. Willkommens-DM",
        "category": "SERVER",
        "description": "Sendet neuen Mitgliedern beim Beitritt eine private Startnachricht.",
        "icon": "chat",
        "fields": [
            ("welcome_dm_enabled", "Willkommens-DM aktiv", "toggle", 0),
            ("welcome_dm_text", "Direktnachricht", "textarea", "Hallo {user}, willkommen auf {server}! Schalte dich im Kanal #verifizierung frei."),
        ],
    },
    {
        "id": "webhook_manager",
        "title": "70. Webhooks",
        "category": "SERVER",
        "description": "Eigene Webhooks, Sendeprofile und Partner-Einträge verwalten.",
        "icon": "code",
        "fields": [
            ("webhook_enabled", "Webhooks aktiv", "toggle", 0),
            ("webhook_channel_id", "Standard-Webhook-Kanal", "channel", ""),
            ("webhook_display_name", "Webhook-Anzeigename", "text", "NXRS Webhook"),
        ],
    },
    {
        "id": "reminders_afk",
        "title": "71. AFK & Timer",
        "category": "SERVER",
        "description": "Persönliche Zeit-Erinnerungen sowie automatischer Abwesenheitsstatus mit Grund.",
        "icon": "timer",
        "fields": [
            ("reminders_enabled", "AFK & Timer aktiv", "toggle", 1),
            ("reminders_log_channel_id", "Abwesenheitshinweiskanal", "channel", ""),
            ("reminders_max_days", "Max. Erinnerungszeitraum (Tage)", "number", 30, 1, 365),
        ],
    },
    {
        "id": "auto_threads",
        "title": "72. Auto-Threads",
        "category": "SERVER",
        "description": "Öffnet automatisch Diskussions-Threads für neue Beiträge in bestimmten Kanälen.",
        "icon": "chat",
        "fields": [
            ("auto_threads_enabled", "Auto-Threads aktiv", "toggle", 1),
            ("auto_threads_channel_id", "Thread-Kanal", "channel", ""),
            ("auto_threads_archive_min", "Automatische Archivierung nach (Minuten)", "number", 1440, 60, 10080),
        ],
    },
    {
        "id": "betterstatus_rpc",
        "title": "73. Bot-Status",
        "category": "SERVER",
        "description": "Wechselnde Statusmeldungen, Aktivitätsanzeige und Live-Zähler.",
        "icon": "star",
        "fields": [
            ("betterstatus_enabled", "Bot-Status aktiv", "toggle", 1),
            ("betterstatus_text", "Statusmeldung", "text", "96 Module · NXRS All-in-One"),
            ("betterstatus_interval_sec", "Wechselintervall (Sek.)", "number", 30, 5, 3600),
        ],
    },
    {
        "id": "role_backup_sync",
        "title": "74. Rollen-Backup",
        "category": "SERVER",
        "description": "Sichert Rollenreihenfolgen und Berechtigungen und erkennt Änderungen.",
        "icon": "refresh",
        "fields": [
            ("role_backup_enabled", "Rollen-Backup aktiv", "toggle", 1),
            ("role_backup_log_channel_id", "Rollensicherungsprotokollkanal", "channel", ""),
            ("role_backup_auto_snap", "Tägliche Sicherung erstellen", "toggle", 1),
        ],
    },
    {
        "id": "channel_templates",
        "title": "75. Kanal-Vorlagen",
        "category": "SERVER",
        "description": "Erstellt vordefinierte Kanalstrukturen für Veranstaltungen oder Projekte.",
        "icon": "hashtag",
        "fields": [
            ("channel_templates_enabled", "Kanal-Vorlagen aktiv", "toggle", 1),
            ("channel_templates_log_id", "Zielprotokollkanal", "channel", ""),
            ("channel_templates_prefix", "Vorlagenvorsatz", "text", "nxrs-"),
        ],
    },
    {
        "id": "command_permissions",
        "title": "76. Befehlsrechte",
        "category": "SERVER",
        "description": "Schaltet Befehle gezielt für Kanäle, Kategorien oder Rollen frei oder sperrt sie.",
        "icon": "lock",
        "fields": [
            ("cmd_perms_enabled", "Befehlsrechte aktiv", "toggle", 1),
            ("cmd_perms_mod_role_id", "Moderationsbefehle-Rolle", "role", ""),
            ("cmd_perms_block_spam", "Spielbefehle in News blockieren", "toggle", 1),
        ],
    },
    {
        "id": "mass_action_tools",
        "title": "77. Massen-Aktionen",
        "category": "SERVER",
        "description": "Löscht Nachrichten gesammelt, vergibt Rollen gebündelt und räumt Threads auf.",
        "icon": "warning",
        "fields": [
            ("mass_action_enabled", "Massen-Aktionen aktiv", "toggle", 1),
            ("mass_action_log_channel_id", "Massenaktionen-Protokollkanal", "channel", ""),
            ("mass_action_max_purge", "Max. Nachrichten pro Bereinigung", "number", 100, 1, 1000),
        ],
    },
    {
        "id": "partner_directory",
        "title": "78. Partner",
        "category": "SERVER",
        "description": "Pflegt Partner-Server, Zuständigkeiten und Partnervorstellungen.",
        "icon": "handshake",
        "fields": [
            ("partner_dir_enabled", "Partner aktiv", "toggle", 1),
            ("partner_dir_channel_id", "Partnerkanal", "channel", ""),
            ("partner_dir_role_id", "Partnerverwaltung-Rolle", "role", ""),
        ],
    },
    {
        "id": "embed_templates_lib",
        "title": "79. Embed-Vorlagen",
        "category": "SERVER",
        "description": "Wiederverwendbare Vorlagen für Ankündigungen, Regeln, Status und Veranstaltungen.",
        "icon": "palette",
        "fields": [
            ("embed_tpl_enabled", "Embed-Vorlagen aktiv", "toggle", 1),
            ("embed_tpl_channel_id", "Standard-Ausgabekanal", "channel", ""),
            ("embed_tpl_default_color", "Standard-Randfarbe", "text", "#a1a1aa"),
        ],
    },
    {
        "id": "audit_export_center",
        "title": "80. Audit-Logs",
        "category": "SERVER",
        "description": "Durchsuchbare Systemprotokolle, Filter nach Modulen und Ereignisverlauf.",
        "icon": "book",
        "fields": [
            ("audit_export_enabled", "Audit-Logs aktiv", "toggle", 1),
            ("audit_export_channel_id", "Protokollkanal", "channel", ""),
            ("audit_export_keep_days", "Aufbewahrungsdauer (Tage)", "number", 90, 1, 3650),
        ],
    },

    # --- TEAM-DASHBOARD (16 MODULE: 81–96) ---
    {
        "id": "team_list",
        "title": "81. Teamliste",
        "category": "TEAM_DASHBOARD",
        "description": "Bis zu 50 Teamrollen eintragen, Titel wählen und optional nur die höchste Rolle anzeigen.",
        "icon": "user",
        "fields": [
            ("team_list_title", "Titel der Teamliste", "text", "🛡️ NXRS Server- & Administrationsteam"),
            ("team_list_channel_id", "Zielkanal", "channel", ""),
            ("team_list_highest_only", "Nur höchste Teamrolle anzeigen", "toggle", 1),
            ("team_roles", "Teamrollen (durch Komma getrennt / JSON, bis zu 50)", "textarea", "Projektleitung, Serverleitung, Head-Admin, Admin, Senior-Mod, Moderator, Supporter, Builder, Developer"),
        ],
    },
    {
        "id": "team_activity",
        "title": "82. Aktivitätscheck",
        "category": "TEAM_DASHBOARD",
        "description": "Team-Aktivitätscheck mit Zielanzahl an Bestätigungen und Frist starten.",
        "icon": "target",
        "fields": [
            ("activity_channel_id", "Aktivitätscheck-Kanal", "channel", ""),
            ("activity_target_count", "Ziel (Anzahl Bestätigungen)", "number", 18, 1, 100),
            ("activity_deadline", "Läuft bis (Datum / Uhrzeit)", "text", "29.11.2026 · 20:00 Uhr"),
        ],
    },
    {
        "id": "team_feedback",
        "title": "83. Team-Feedback",
        "category": "TEAM_DASHBOARD",
        "description": "Rückmeldungsbereich für Sternebewertungen und Begründungen zu Teammitgliedern.",
        "icon": "star",
        "fields": [
            ("feedback_channel_id", "Rückmeldungskanal", "channel", ""),
            ("feedback_anon_allowed", "Anonyme Einsendungen erlauben", "toggle", 0),
        ],
    },
    {
        "id": "team_updates",
        "title": "84. Team-Updates",
        "category": "TEAM_DASHBOARD",
        "description": "Beförderungen, Rückstufungen und interne Team-Neuigkeiten veröffentlichen.",
        "icon": "handshake",
        "fields": [
            ("team_updates_channel_id", "Zielkanal für Team-Neuigkeiten", "channel", ""),
            ("team_updates_json", "Verlauf (JSON)", "textarea", "[]"),
        ],
    },
    {
        "id": "team_applications",
        "title": "85. Bewerbungen",
        "category": "TEAM_DASHBOARD",
        "description": "Bewerbungsphasen, Fragen und Testabläufe für Bewerber steuern.",
        "icon": "palette",
        "fields": [
            ("applications_enabled", "Bewerbungsphase geöffnet", "toggle", 1),
            ("applications_channel_id", "Bewerbungsprotokollkanal", "channel", ""),
            ("applications_review_role_id", "Prüferrolle (Teamleitung)", "role", ""),
            ("applications_questions", "Bewerbungsfragen", "textarea", "1. Wie alt bist du und wie viel Zeit hast du täglich?\n2. Warum möchtest du Teil des NXRS-Teams werden?\n3. Wie gehst du in hektischen Support-Situationen vor?"),
        ],
    },
    {
        "id": "team_absences",
        "title": "86. Abwesenheiten",
        "category": "TEAM_DASHBOARD",
        "description": "Urlaub, Prüfungsphasen oder Abmeldungen von Teammitgliedern verwalten.",
        "icon": "timer",
        "fields": [
            ("absences_channel_id", "Abwesenheitsprotokollkanal", "channel", ""),
            ("absences_json", "Aktive Abwesenheiten (JSON)", "textarea", "[]"),
        ],
    },
    {
        "id": "team_warns",
        "title": "87. Team-Warns",
        "category": "TEAM_DASHBOARD",
        "description": "Interne Team-Verwarnungen und Hinweise dokumentieren.",
        "icon": "warning",
        "fields": [
            ("team_warns_channel_id", "Protokollkanal für Team-Verwarnungen", "channel", ""),
            ("team_warns_json", "Einträge (JSON)", "textarea", "[]"),
        ],
    },
    {
        "id": "team_complaints",
        "title": "88. Beschwerden",
        "category": "TEAM_DASHBOARD",
        "description": "Vertrauliche Beschwerden direkt an die Teamleitung übermitteln.",
        "icon": "lock",
        "fields": [
            ("complaints_enabled", "Beschwerden aktiv", "toggle", 1),
            ("complaints_channel_id", "Leitungskanal", "channel", ""),
            ("complaints_lead_role_id", "Teamleitungsrolle", "role", ""),
        ],
    },
    {
        "id": "team_shifts",
        "title": "89. Schichtplan",
        "category": "TEAM_DASHBOARD",
        "description": "Ein- und Ausstempeln im Dienst sowie Dienstzeitauswertung.",
        "icon": "timer",
        "fields": [
            ("shifts_enabled", "Schichtplan aktiv", "toggle", 0),
            ("shifts_log_channel_id", "Dienstzeitprotokollkanal", "channel", ""),
            ("shifts_onduty_role_id", "Im-Dienst-Rolle", "role", ""),
        ],
    },
    {
        "id": "team_todos",
        "title": "90. To-Dos",
        "category": "TEAM_DASHBOARD",
        "description": "Aufgaben und Projekte für Moderatoren, Entwickler und Erbauer zuweisen.",
        "icon": "check",
        "fields": [
            ("todos_channel_id", "Aufgabenkanal", "channel", ""),
            ("todos_json", "Offene Aufgaben (JSON)", "textarea", "[]"),
        ],
    },
    {
        "id": "team_calendar",
        "title": "91. Team-Kalender",
        "category": "TEAM_DASHBOARD",
        "description": "Teambesprechungen, Schulungen und Fraktionstreffen planen.",
        "icon": "timer",
        "fields": [
            ("team_calendar_enabled", "Team-Kalender aktiv", "toggle", 1),
            ("team_calendar_channel_id", "Team-Kalenderkanal", "channel", ""),
            ("team_calendar_next_slot", "Nächste Teambesprechung", "text", "Sonntag · 19:00 Uhr · Besprechung 1"),
        ],
    },
    {
        "id": "team_permissions",
        "title": "92. Team-Rechte",
        "category": "TEAM_DASHBOARD",
        "description": "Legt fest, welche Teamrollen Zugriff auf einzelne Module im NXRS-Dashboard erhalten.",
        "icon": "shield",
        "fields": [
            ("team_perms_enabled", "Team-Rechte aktiv", "toggle", 1),
            ("team_perms_mod_role_id", "Moderation & Tickets Zugriff", "role", ""),
            ("team_perms_lead_role_id", "Vollzugriff Team & Fraktionen", "role", ""),
        ],
    },
    {
        "id": "team_onboarding_steps",
        "title": "93. Einarbeitung",
        "category": "TEAM_DASHBOARD",
        "description": "Checkliste und Einarbeitungsschritte für neue Teammitglieder.",
        "icon": "check",
        "fields": [
            ("team_onboarding_enabled", "Einarbeitung aktiv", "toggle", 1),
            ("team_onboarding_channel_id", "Einarbeitungskanal", "channel", ""),
            ("team_onboarding_mentor_role_id", "Betreuerrolle", "role", ""),
        ],
    },
    {
        "id": "team_quotas_stats",
        "title": "94. Team-Ziele",
        "category": "TEAM_DASHBOARD",
        "description": "Wochenziele für bearbeitete Tickets, Moderationen und Dienststunden auswerten.",
        "icon": "trophy",
        "fields": [
            ("team_quotas_enabled", "Team-Ziele aktiv", "toggle", 1),
            ("team_quotas_channel_id", "Auswertungskanal", "channel", ""),
            ("team_quotas_weekly_tickets", "Wochenziel Tickets pro Teammitglied", "number", 25, 1, 2000),
        ],
    },
    {
        "id": "team_promotions_log",
        "title": "95. Rang-Chronik",
        "category": "TEAM_DASHBOARD",
        "description": "Chronik aller Rangaufstiege, Testphasen und Teamauszeichnungen.",
        "icon": "star",
        "fields": [
            ("team_promotions_enabled", "Rang-Chronik aktiv", "toggle", 1),
            ("team_promotions_channel_id", "Rangchronik-Kanal", "channel", ""),
            ("team_promotions_show_reason", "Begründung im Embed anzeigen", "toggle", 1),
        ],
    },
    {
        "id": "team_handover_notes",
        "title": "96. Übergabe",
        "category": "TEAM_DASHBOARD",
        "description": "Übergabenotizen zwischen Schichten und offene Punkte für die Leitung.",
        "icon": "book",
        "fields": [
            ("team_handover_enabled", "Übergabe aktiv", "toggle", 1),
            ("team_handover_channel_id", "Übergabekanal", "channel", ""),
            ("team_handover_pin_latest", "Aktuelle Übergabe hervorheben", "toggle", 1),
        ],
    },
]

# ==============================================================================
# AUTOMATISCHE ABLEITUNG ALLER SCHEMA-LISTEN AUS FIELD_GROUPS (NULL FEHLERPOTENZIAL)
# ==============================================================================
DEFAULT_CONFIG = {
    "is_premium": 0,
    "premium_key": "",
    "ticket_panels_json": "[]",
    "module_embeds": "{}",
}
BOOL_FIELDS = {"is_premium"}
INT_FIELDS = {}
CHANNEL_FIELDS = set()
ROLE_FIELDS = set()
MODULE_PRIMARY_CHANNEL = {}

for _grp in FIELD_GROUPS:
    _first_ch = None
    for _f in _grp["fields"]:
        _key, _label, _kind, _default = _f[0], _f[1], _f[2], _f[3]
        DEFAULT_CONFIG[_key] = _default
        if _kind == "toggle":
            BOOL_FIELDS.add(_key)
        elif _kind == "number":
            _low = _f[4] if len(_f) > 4 else 0
            _high = _f[5] if len(_f) > 5 else 100000
            INT_FIELDS[_key] = (_low, _high)
        elif _kind == "channel":
            CHANNEL_FIELDS.add(_key)
            if _first_ch is None:
                _first_ch = _key
        elif _kind == "role":
            ROLE_FIELDS.add(_key)
    MODULE_PRIMARY_CHANNEL[_grp["id"]] = _first_ch

LEGACY_KEYS = set(DEFAULT_CONFIG) & {
    "mod_log_channel_id", "welcome_channel_id", "leave_channel_id", "welcome_message", "leave_message",
    "links_enabled", "spam_enabled", "spam_limit", "spam_window_seconds",
}

MODULE_ICON_MAP = {g["id"]: g["icon"] for g in FIELD_GROUPS}

app = Flask(__name__)
app.secret_key = SECRET_KEY or secrets.token_hex(32)
app.config.update(
    SESSION_PERMANENT=True,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=REDIRECT_URI.startswith("https://"),
    PERMANENT_SESSION_LIFETIME=60 * 60 * 12,
)


def no_cache_json(payload, status=200):
    resp = jsonify(payload)
    resp.status_code = status
    resp.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    resp.headers["Pragma"] = "no-cache"
    return resp


def get_db_connection():
    conn = sqlite3.connect(DATABASE_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    return conn


def ensure_db():
    with get_db_connection() as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS guild_settings (
            guild_id TEXT PRIMARY KEY, mod_log_channel_id TEXT NOT NULL DEFAULT '',
            welcome_channel_id TEXT NOT NULL DEFAULT '', leave_channel_id TEXT NOT NULL DEFAULT '',
            welcome_message TEXT NOT NULL DEFAULT 'Willkommen {user} auf {server}!',
            leave_message TEXT NOT NULL DEFAULT '{user} hat den Server verlassen.',
            links_enabled INTEGER NOT NULL DEFAULT 0, spam_enabled INTEGER NOT NULL DEFAULT 0,
            spam_limit INTEGER NOT NULL DEFAULT 5, spam_window_seconds INTEGER NOT NULL DEFAULT 8)""")
        conn.execute("CREATE TABLE IF NOT EXISTS guild_config (guild_id TEXT PRIMARY KEY, config_json TEXT NOT NULL DEFAULT '{}')")
        conn.execute("CREATE TABLE IF NOT EXISTS user_guilds (discord_id TEXT PRIMARY KEY, guilds_json TEXT NOT NULL DEFAULT '[]')")
        conn.execute("""CREATE TABLE IF NOT EXISTS member_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            guild_id TEXT NOT NULL,
            event_type TEXT NOT NULL CHECK(event_type IN ('join', 'leave')),
            created_at INTEGER NOT NULL
        )""")
        conn.execute("""CREATE TABLE IF NOT EXISTS server_backups (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            guild_id TEXT NOT NULL,
            backup_name TEXT NOT NULL,
            snapshot_json TEXT NOT NULL,
            summary_text TEXT NOT NULL,
            created_at INTEGER NOT NULL
        )""")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_member_events_guild_time ON member_events(guild_id, event_type, created_at)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_server_backups_guild ON server_backups(guild_id, created_at DESC)")


ensure_db()


def save_user_guilds(discord_id, guilds):
    with get_db_connection() as conn:
        conn.execute(
            "INSERT INTO user_guilds(discord_id, guilds_json) VALUES(?, ?) ON CONFLICT(discord_id) DO UPDATE SET guilds_json=excluded.guilds_json",
            (str(discord_id), json.dumps(guilds, ensure_ascii=False)),
        )
        conn.commit()


def load_user_guilds(discord_id):
    if not discord_id:
        return []
    with get_db_connection() as conn:
        row = conn.execute("SELECT guilds_json FROM user_guilds WHERE discord_id=?", (str(discord_id),)).fetchone()
        if row:
            try:
                parsed = json.loads(row["guilds_json"])
                if isinstance(parsed, list):
                    return parsed
            except (TypeError, ValueError):
                pass
    return []


def sync_guild_meta_in_user_guilds(discord_id, guild_id, guild_info):
    if not discord_id or not isinstance(guild_info, dict):
        return
    name = guild_info.get("name")
    icon = guild_info.get("icon")
    if not name and icon is None:
        return
    guilds = load_user_guilds(discord_id)
    changed = False
    for g in guilds:
        if str(g.get("id")) == str(guild_id):
            if name and g.get("name") != name:
                g["name"] = name
                changed = True
            if "icon" in guild_info and g.get("icon") != icon:
                g["icon"] = icon
                changed = True
            break
    if changed:
        save_user_guilds(discord_id, guilds)


DISCORD_ADMIN_PERMISSION = 0x8


def has_admin_permission(guild):
    if not isinstance(guild, dict):
        return False
    if guild.get("owner") is True:
        return True
    try:
        perms = int(str(guild.get("permissions", "0")))
    except (TypeError, ValueError):
        return False
    return bool(perms & DISCORD_ADMIN_PERMISSION)


def manageable_guild(guild_id):
    if not guild_id.isdecimal():
        abort(400, "Ungültige Server-ID.")
    if not session.get("discord_id"):
        abort(401, "Bitte melde dich zuerst mit Discord an.")
    for guild in load_user_guilds(session.get("discord_id")):
        if str(guild.get("id")) == guild_id and has_admin_permission(guild):
            return
    abort(403, "Du brauchst Administrator-Berechtigung auf diesem Server, um das Dashboard zu nutzen.")


def get_bot_token():
    return BOT_TOKEN or os.getenv("DISCORD_TOKEN") or os.getenv("TOKEN") or ""


def discord_bot_request(method, endpoint, payload=None):
    token = get_bot_token()
    if not token:
        return None, "Kein DISCORD_TOKEN konfiguriert."
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {
        "Authorization": f"Bot {token}",
        "User-Agent": "DiscordBot (https://discord.com, 10)",
    }
    if payload is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(f"{DISCORD_API}{endpoint}", data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=8) as response:
            body = response.read().decode("utf-8", errors="replace")
            return (json.loads(body) if body else {}), None
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8", errors="replace")
        return None, f"Discord HTTP {e.code}: {err_body[:180]}"
    except Exception as e:
        return None, str(e)


def discord_bot_get(endpoint):
    data, err = discord_bot_request("GET", endpoint)
    if err:
        return None
    return data


def fetch_text_channels(guild_id):
    data = discord_bot_get(f"/guilds/{guild_id}/channels")
    if not isinstance(data, list):
        return []
    categories = {str(c["id"]): c["name"] for c in data if c.get("type") == 4}
    channels = []
    for c in data:
        if c.get("type") in (0, 2, 5):
            parent_id = str(c.get("parent_id") or "")
            prefix = "🔊 " if c.get("type") == 2 else ""
            channels.append({
                "id": str(c["id"]),
                "name": f"{prefix}{c['name']}",
                "type": c.get("type", 0),
                "category": categories.get(parent_id, ""),
                "position": c.get("position", 0),
            })
    channels.sort(key=lambda x: (x["category"], x["position"], x["name"]))
    return channels


def fetch_guild_roles(guild_id):
    data = discord_bot_get(f"/guilds/{guild_id}/roles")
    if not isinstance(data, list):
        return []
    roles = []
    for r in data:
        if str(r.get("id")) == str(guild_id):
            continue
        if r.get("managed"):
            continue
        color_int = int(r.get("color") or 0)
        color_hex = f"#{color_int:06x}" if color_int > 0 else "#a1a1aa"
        roles.append({
            "id": str(r["id"]),
            "name": r.get("name", "Rolle"),
            "color": color_hex,
            "position": int(r.get("position") or 0),
        })
    roles.sort(key=lambda x: (-x["position"], x["name"].lower()))
    return roles


def bounded_int(value, name, minimum, maximum):
    try:
        number = int(value)
    except (TypeError, ValueError):
        abort(400, f"{name} muss eine Zahl sein.")
    if not minimum <= number <= maximum:
        abort(400, f"{name} muss zwischen {minimum} und {maximum} liegen.")
    return number


def get_config(guild_id):
    config = DEFAULT_CONFIG.copy()
    with get_db_connection() as conn:
        legacy = conn.execute("SELECT * FROM guild_settings WHERE guild_id=?", (guild_id,)).fetchone()
        if legacy:
            for key in LEGACY_KEYS:
                if key in legacy.keys():
                    config[key] = legacy[key]
        row = conn.execute("SELECT config_json FROM guild_config WHERE guild_id=?", (guild_id,)).fetchone()
        if row:
            try:
                saved = json.loads(row["config_json"])
                if isinstance(saved, dict):
                    config.update(saved)
            except (TypeError, ValueError):
                app.logger.exception("Invalid guild config")
    return config


def parse_payload(payload):
    if not isinstance(payload, dict):
        abort(400, "JSON-Objekt erwartet.")
    result = DEFAULT_CONFIG.copy()
    for key in BOOL_FIELDS:
        try:
            value = int(payload.get(key, result[key]))
        except (TypeError, ValueError):
            abort(400, f"{key} muss 0 oder 1 sein.")
        if value not in (0, 1):
            abort(400, f"{key} muss 0 oder 1 sein.")
        result[key] = value
    for key, (low, high) in INT_FIELDS.items():
        result[key] = bounded_int(payload.get(key, result[key]), key, low, high)
    for key, default in DEFAULT_CONFIG.items():
        if key in BOOL_FIELDS or key in INT_FIELDS:
            continue
        value = payload.get(key, default)
        max_len = 50000 if key.endswith("_json") or key == "module_embeds" else 3000
        result[key] = json.dumps(value, ensure_ascii=False) if isinstance(value, (dict, list)) else str(value or "")[:max_len]
    return result


def replace_discord_vars(text, guild_name, username, member_count):
    return (
        (text or "")
        .replace("{user}", f"@{username}")
        .replace("{server}", guild_name)
        .replace("{memberCount}", str(member_count))
        .replace("%USER%", f"@{username}")
        .replace("%USERNAME%", username)
        .replace("%SERVER%", guild_name)
    )


def build_icon_png(icon_name):
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        return None
    img = Image.new("RGBA", (64, 64), (16, 16, 20, 255))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle([4, 4, 60, 60], radius=16, fill=(32, 32, 38, 255), outline=(161, 161, 170, 255), width=2)
    draw.ellipse([20, 20, 44, 44], outline=(255, 255, 255, 255), width=4)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


@app.route("/api/embed-icon/<icon_name>.png")
def embed_icon_png(icon_name):
    clean = "".join(ch for ch in icon_name if ch.isalnum() or ch in ("_", "-"))[:32]
    png = build_icon_png(clean)
    if not png:
        abort(404)
    return Response(png, mimetype="image/png", headers={"Cache-Control": "public, max-age=86400"})


@app.route("/media/<asset_name>")
def serve_root_media(asset_name):
    filename = ALLOWED_ROOT_IMAGES.get(asset_name)
    if not filename:
        abort(404)
    filepath = os.path.join(BASE_DIR, filename)
    if not os.path.isfile(filepath):
        abort(404)
    with open(filepath, "rb") as f:
        data = f.read()
    return Response(data, mimetype="image/jpeg", headers={"Cache-Control": "public, max-age=3600"})


@app.errorhandler(Exception)
def handle_exception(e):
    return f"<pre style='background:#09090b;color:#e4e4e7;padding:20px;font-family:monospace'>{traceback.format_exc()}</pre>", 500


@app.route("/")
def index():
    safe_html = DASHBOARD_HTML.replace("{#", "{ #")
    return render_template_string(
        safe_html,
        logged_in=bool(session.get("discord_id")),
        username=session.get("username", ""),
        field_groups=FIELD_GROUPS,
        field_groups_json=json.dumps(FIELD_GROUPS),
        bool_fields_json=json.dumps(sorted(BOOL_FIELDS)),
        int_fields_json=json.dumps(sorted(INT_FIELDS.keys())),
        channel_fields_json=json.dumps(sorted(CHANNEL_FIELDS)),
        role_fields_json=json.dumps(sorted(ROLE_FIELDS)),
        primary_channels_json=json.dumps(MODULE_PRIMARY_CHANNEL),
    )


@app.route("/health")
def health_check():
    return jsonify({"ok": True, "modules": len(FIELD_GROUPS), "theme": "nxrs-graphite"})


@app.route("/api/auth-status")
def auth_status():
    return no_cache_json({
        "authenticated": bool(session.get("discord_id")),
        "username": session.get("username"),
        "oauth_client_configured": bool(CLIENT_ID and CLIENT_SECRET),
        "secure_cookie": app.config["SESSION_COOKIE_SECURE"],
    })


@app.route("/login")
def login():
    if not CLIENT_ID or not CLIENT_SECRET:
        abort(500, "DISCORD_CLIENT_ID und DISCORD_CLIENT_SECRET müssen gesetzt sein.")
    state = secrets.token_urlsafe(32)
    session["oauth_state"] = state
    params = {
        "client_id": CLIENT_ID,
        "redirect_uri": REDIRECT_URI,
        "response_type": "code",
        "scope": "identify guilds",
        "state": state,
    }
    return redirect(f"https://discord.com/oauth2/authorize?{urlencode(params)}")


@app.route("/callback")
def callback():
    if request.args.get("error"):
        return redirect(url_for("index", login_error="discord"))
    code, state = request.args.get("code"), request.args.get("state", "")
    expected = session.pop("oauth_state", "")
    if not code or not expected or not secrets.compare_digest(state, expected):
        return redirect(url_for("index", login_error="state"))
    try:
        token_response = requests.post(
            f"{DISCORD_API}/oauth2/token",
            data={
                "client_id": CLIENT_ID,
                "client_secret": CLIENT_SECRET,
                "grant_type": "authorization_code",
                "code": code,
                "redirect_uri": REDIRECT_URI,
            },
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            timeout=15,
        )
        token_response.raise_for_status()
        headers = {"Authorization": f"Bearer {token_response.json()['access_token']}"}
        user_response = requests.get(f"{DISCORD_API}/users/@me", headers=headers, timeout=15)
        guild_response = requests.get(f"{DISCORD_API}/users/@me/guilds", headers=headers, timeout=15)
        user_response.raise_for_status()
        guild_response.raise_for_status()
    except (requests.RequestException, KeyError, ValueError):
        app.logger.exception("Discord OAuth failed")
        return redirect(url_for("index", login_error="discord_api"))
    user = user_response.json()
    session.clear()
    session.permanent = True
    session["discord_id"] = str(user["id"])
    session["username"] = user.get("global_name") or user.get("username", "Discord User")
    session["avatar"] = user.get("avatar")
    cleaned_guilds = [
        {
            "id": str(g.get("id", "")),
            "name": g.get("name", "Unbenannter Server"),
            "icon": g.get("icon"),
            "permissions": str(g.get("permissions", "0")),
            "owner": bool(g.get("owner")),
        }
        for g in guild_response.json()
    ]
    save_user_guilds(user["id"], cleaned_guilds)
    return redirect(url_for("index", login_success="1"))


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))


@app.route("/api/guilds")
def list_guilds():
    raw_guilds = load_user_guilds(session.get("discord_id"))
    guilds = [g for g in raw_guilds if has_admin_permission(g)]
    ids = [g["id"] for g in guilds]
    configured = set()
    if ids:
        marks = ",".join("?" for _ in ids)
        with get_db_connection() as conn:
            configured = {
                r["guild_id"]
                for r in conn.execute(f"SELECT guild_id FROM guild_config WHERE guild_id IN ({marks})", ids).fetchall()
            }
    return no_cache_json({
        "demo_mode": not bool(session.get("discord_id")),
        "guilds": [
            {
                "id": g["id"],
                "name": g.get("name", "Unbenannter Server"),
                "icon": g.get("icon"),
                "configured": g["id"] in configured or bool(g.get("configured")),
            }
            for g in guilds
        ],
    })


@app.route("/api/guilds/<guild_id>/channels")
@app.route("/api/channels/<guild_id>")
@app.route("/api/channels")
def api_guild_channels(guild_id=None):
    if not guild_id or guild_id == "undefined":
        guild_id = request.args.get("guild_id", "")
    manageable_guild(guild_id)
    channels = fetch_text_channels(guild_id)
    return no_cache_json({"channels": channels})


@app.route("/api/guilds/<guild_id>/roles")
def api_guild_roles(guild_id):
    manageable_guild(guild_id)
    roles = fetch_guild_roles(guild_id)
    return no_cache_json({"roles": roles})


@app.route("/api/guilds/<guild_id>/create-birthday-role", methods=["POST"])
def create_birthday_role(guild_id):
    manageable_guild(guild_id)
    payload = request.get_json(silent=True) or {}
    role_name = str(payload.get("name") or "🎂 Geburtstagskind").strip()[:80]
    res, err = discord_bot_request(
        "POST",
        f"/guilds/{guild_id}/roles",
        {"name": role_name, "color": 0xA1A1AA, "hoist": True, "mentionable": True},
    )
    if err:
        return no_cache_json({"error": f"Konnte Geburtstagsrolle nicht erstellen: {err}"}, 502)
    return no_cache_json({"ok": True, "role": res})


@app.route("/api/guilds/<guild_id>/backups", methods=["GET", "POST"])
def guild_backups(guild_id):
    manageable_guild(guild_id)
    cfg = get_config(guild_id)
    max_backups = 10 if int(cfg.get("is_premium", 0)) == 1 else 1

    if request.method == "POST":
        with get_db_connection() as conn:
            existing = conn.execute("SELECT COUNT(*) AS cnt FROM server_backups WHERE guild_id=?", (guild_id,)).fetchone()["cnt"]
            if existing >= max_backups:
                msg = f"Limit erreicht: Im {'NXRS PRO' if max_backups == 10 else 'Free'}-Plan sind maximal {max_backups} Backup(s) möglich."
                return no_cache_json({"error": msg}, 400)

        payload = request.get_json(silent=True) or {}
        backup_name = str(payload.get("name") or "Manuelles Server-Backup").strip()[:80]

        guild_info, _ = discord_bot_request("GET", f"/guilds/{guild_id}")
        channels, c_err = discord_bot_request("GET", f"/guilds/{guild_id}/channels")
        roles, _ = discord_bot_request("GET", f"/guilds/{guild_id}/roles")

        if c_err or not isinstance(channels, list):
            return no_cache_json({
                "error": f"Kanäle konnten nicht von Discord geladen werden ({c_err or 'keine Daten'}). Prüfe DISCORD_TOKEN und ob der Bot auf dem Server ist."
            }, 502)

        guild_dict = guild_info if isinstance(guild_info, dict) else {}
        roles_list = roles if isinstance(roles, list) else []

        snapshot = {
            "guild": {
                "name": guild_dict.get("name"),
                "verification_level": guild_dict.get("verification_level"),
                "default_message_notifications": guild_dict.get("default_message_notifications"),
                "explicit_content_filter": guild_dict.get("explicit_content_filter"),
            },
            "roles": roles_list,
            "channels": channels,
        }
        summary = f"{len(roles_list)} Rollen · {len(channels)} Kanäle · Server-Einstellungen"

        with get_db_connection() as conn:
            conn.execute(
                "INSERT INTO server_backups(guild_id, backup_name, snapshot_json, summary_text, created_at) VALUES(?, ?, ?, ?, ?)",
                (guild_id, backup_name, json.dumps(snapshot, ensure_ascii=False), summary, int(time.time())),
            )
            conn.commit()

    with get_db_connection() as conn:
        rows = conn.execute(
            "SELECT id, backup_name, snapshot_json, summary_text, created_at FROM server_backups WHERE guild_id=? ORDER BY created_at DESC",
            (guild_id,),
        ).fetchall()

    result_backups = []
    for r in rows:
        try:
            snap = json.loads(r["snapshot_json"] or "{}")
        except (TypeError, ValueError):
            snap = {}
        raw_ch = snap.get("channels") if isinstance(snap.get("channels"), list) else []
        clean_ch = [
            {
                "id": str(c.get("id", "")),
                "name": str(c.get("name", "unbenannt")),
                "type": int(c.get("type", 0)),
                "parent_id": str(c.get("parent_id") or ""),
            }
            for c in raw_ch if isinstance(c, dict)
        ]
        result_backups.append({
            "id": r["id"],
            "name": r["backup_name"],
            "summary": r["summary_text"],
            "channels": clean_ch,
            "created_at": r["created_at"],
        })

    return no_cache_json({
        "max_backups": max_backups,
        "backups": result_backups,
    })


@app.route("/api/guilds/<guild_id>/backups/<int:backup_id>", methods=["DELETE"])
def delete_guild_backup(guild_id, backup_id):
    manageable_guild(guild_id)
    with get_db_connection() as conn:
        conn.execute("DELETE FROM server_backups WHERE guild_id=? AND id=?", (guild_id, backup_id))
        conn.commit()
    return no_cache_json({"ok": True})


@app.route("/api/guilds/<guild_id>/backups/<int:backup_id>/restore", methods=["POST"])
def restore_guild_backup(guild_id, backup_id):
    manageable_guild(guild_id)
    with get_db_connection() as conn:
        row = conn.execute(
            "SELECT backup_name, snapshot_json FROM server_backups WHERE guild_id=? AND id=?",
            (guild_id, backup_id),
        ).fetchone()
    if not row:
        return no_cache_json({"error": "Backup nicht gefunden."}, 404)

    snapshot = json.loads(row["snapshot_json"] or "{}")
    guild_settings = snapshot.get("guild") or {}
    if guild_settings.get("name"):
        discord_bot_request("PATCH", f"/guilds/{guild_id}", {"name": guild_settings["name"]})

    live_channels, _ = discord_bot_request("GET", f"/guilds/{guild_id}/channels")
    existing_by_type_name = {
        (int(c.get("type", 0)), str(c.get("name", "")).lower())
        for c in (live_channels or []) if isinstance(c, dict)
    }

    saved_channels = snapshot.get("channels") or []
    categories = [c for c in saved_channels if isinstance(c, dict) and int(c.get("type", 0)) == 4]
    non_categories = [c for c in saved_channels if isinstance(c, dict) and int(c.get("type", 0)) != 4]

    old_to_new_cat = {}
    created_channels = 0

    for cat in sorted(categories, key=lambda x: int(x.get("position", 0))):
        cname = str(cat.get("name") or "").strip()
        if not cname:
            continue
        if (4, cname.lower()) in existing_by_type_name:
            continue
        created, err = discord_bot_request("POST", f"/guilds/{guild_id}/channels", {
            "name": cname[:100],
            "type": 4,
            "position": int(cat.get("position", 0)),
        })
        if not err and isinstance(created, dict) and created.get("id"):
            old_to_new_cat[str(cat.get("id"))] = str(created["id"])
            created_channels += 1

    for ch in sorted(non_categories, key=lambda x: int(x.get("position", 0))):
        ctype = int(ch.get("type", 0))
        if ctype not in (0, 2, 5):
            continue
        cname = str(ch.get("name") or "").strip()
        if not cname:
            continue
        if (ctype, cname.lower()) in existing_by_type_name:
            continue
        payload_ch = {
            "name": cname[:100],
            "type": ctype,
            "position": int(ch.get("position", 0)),
        }
        old_parent = str(ch.get("parent_id") or "")
        if old_parent and old_parent in old_to_new_cat:
            payload_ch["parent_id"] = old_to_new_cat[old_parent]
        if ctype == 0 and ch.get("topic"):
            payload_ch["topic"] = str(ch["topic"])[:1024]
        overwrites = _build_channel_overwrites(ch.get("permission_overwrites"))
        if overwrites:
            payload_ch["permission_overwrites"] = overwrites
        _, err = discord_bot_request("POST", f"/guilds/{guild_id}/channels", payload_ch)
        if not err:
            created_channels += 1

    return no_cache_json({
        "ok": True,
        "created_channels": created_channels,
        "message": f"Restore für „{row['backup_name']}“ abgeschlossen: {created_channels} fehlende Kanal/Kategorie neu angelegt.",
    })

def _build_channel_overwrites(raw_overwrites, role_id_map=None):
    role_map = role_id_map or {}
    cleaned = []
    if not isinstance(raw_overwrites, list):
        return cleaned
    for ow in raw_overwrites:
        if not isinstance(ow, dict):
            continue
        ow_type = ow.get("type")
        target_id = str(ow.get("id") or "")
        if not target_id or ow_type not in (0, 1):
            continue
        mapped_id = role_map.get(target_id, target_id) if ow_type == 0 else target_id
        cleaned.append({
            "id": mapped_id,
            "type": ow_type,
            "allow": str(ow.get("allow", "0")),
            "deny": str(ow.get("deny", "0")),
        })
    return cleaned



@app.route("/api/guilds/<guild_id>/member-event", methods=["POST"])
def record_member_event(guild_id):
    auth_header = request.headers.get("Authorization", "")
    bot_token = get_bot_token()
    if not bot_token or auth_header != f"Bot {bot_token}":
        abort(401, "Nicht autorisiert.")
    if not guild_id.isdecimal():
        abort(400, "Ungültige Server-ID.")
    payload = request.get_json(silent=True) or {}
    event_type = str(payload.get("event_type") or "").strip().lower()
    if event_type not in ("join", "leave"):
        abort(400, "event_type muss 'join' oder 'leave' sein.")
    with get_db_connection() as conn:
        conn.execute(
            "INSERT INTO member_events(guild_id, event_type, created_at) VALUES(?, ?, ?)",
            (guild_id, event_type, int(time.time())),
        )
        conn.commit()
    return no_cache_json({"ok": True})


@app.route("/api/guilds/<guild_id>/overview")
def guild_overview(guild_id):
    manageable_guild(guild_id)
    guild_info = discord_bot_get(f"/guilds/{guild_id}?with_counts=true") or {}
    channels_raw = discord_bot_get(f"/guilds/{guild_id}/channels") or []

    if isinstance(guild_info, dict) and guild_info.get("id"):
        sync_guild_meta_in_user_guilds(session.get("discord_id"), guild_id, guild_info)

    member_count = guild_info.get("approximate_member_count") or guild_info.get("member_count") or "—"
    roles_list = guild_info.get("roles") if isinstance(guild_info.get("roles"), list) else None
    roles_count = (max(0, len(roles_list) - 1) if roles_list is not None else "—")
    text_channels = [c for c in channels_raw if isinstance(c, dict) and c.get("type") in (0, 2, 5)]
    categories = [c for c in channels_raw if isinstance(c, dict) and c.get("type") == 4]

    now_ts = int(time.time())
    week_ago = now_ts - (7 * 24 * 3600)
    with get_db_connection() as conn:
        joins_7d = conn.execute(
            "SELECT COUNT(*) AS cnt FROM member_events WHERE guild_id=? AND event_type='join' AND created_at>=?",
            (guild_id, week_ago),
        ).fetchone()["cnt"]
        leaves_7d = conn.execute(
            "SELECT COUNT(*) AS cnt FROM member_events WHERE guild_id=? AND event_type='leave' AND created_at>=?",
            (guild_id, week_ago),
        ).fetchone()["cnt"]

    numeric_members = member_count if isinstance(member_count, int) and member_count > 0 else None
    if numeric_members:
        join_pct = f"+{(joins_7d / numeric_members) * 100:.1f}%"
        leave_pct = f"-{(leaves_7d / numeric_members) * 100:.1f}%"
    else:
        join_pct = f"+{joins_7d} (7T)" if joins_7d else "0.0%"
        leave_pct = f"-{leaves_7d} (7T)" if leaves_7d else "0.0%"

    fallback_name = next((g.get("name") for g in load_user_guilds(session.get("discord_id")) if g.get("id") == guild_id), None)

    return no_cache_json({
        "name": guild_info.get("name") or fallback_name,
        "icon": guild_info.get("icon"),
        "members": member_count,
        "channels": len(text_channels) if channels_raw else "—",
        "categories": len(categories) if channels_raw else 0,
        "roles": roles_count,
        "bot_in_guild": bool(guild_info),
        "joins_7d": joins_7d,
        "leaves_7d": leaves_7d,
        "join_pct": join_pct,
        "leave_pct": leave_pct,
    })


@app.route("/api/guilds/<guild_id>/settings", methods=["GET", "POST"])
def guild_guild_settings(guild_id):
    manageable_guild(guild_id)
    if request.method == "POST":
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict):
            abort(400, "JSON-Objekt erwartet.")
        selected = {str(payload.get(k, "")) for k in CHANNEL_FIELDS if payload.get(k)}
        allowed = {str(c["id"]) for c in fetch_text_channels(guild_id)}
        selected = {s for s in selected if s}
        if selected and allowed and not selected.issubset(allowed):
            abort(400, "Bitte wähle nur Kanäle dieses Servers aus.")

        config = parse_payload(payload)

        with get_db_connection() as conn:
            conn.execute(
                """INSERT INTO guild_config(guild_id, config_json)
                   VALUES(?, ?)
                   ON CONFLICT(guild_id) DO UPDATE SET config_json=excluded.config_json""",
                (guild_id, json.dumps(config, ensure_ascii=False)),
            )
            conn.commit()

    return no_cache_json({"settings": get_config(guild_id)})


@app.route("/api/guilds/<guild_id>/send-embed", methods=["POST"])
def send_guild_embed(guild_id):
    manageable_guild(guild_id)
    payload = request.get_json(silent=True) or {}
    channel_id = str(payload.get("channel_id") or "").strip()
    if not channel_id or not channel_id.isdecimal():
        return jsonify({"error": "Bitte wähle zuerst einen gültigen Zielkanal aus."}), 400

    guild_name = next((g.get("name") for g in load_user_guilds(session.get("discord_id")) if g.get("id") == guild_id), "Discord Server")
    guild_info = discord_bot_get(f"/guilds/{guild_id}?with_counts=true") or {}
    member_count = guild_info.get("approximate_member_count") or guild_info.get("member_count") or "—"
    username = session.get("username") or "Admin"

    module_id = str(payload.get("module_id") or "").strip()
    module_title = str(payload.get("module_title") or "").strip()
    icon_key = MODULE_ICON_MAP.get(module_id, "overview")

    enabled = bool(payload.get("enabled", 1))
    content = replace_discord_vars(str(payload.get("content") or ""), guild_name, username, member_count).strip()
    title = replace_discord_vars(str(payload.get("title") or ""), guild_name, username, member_count).strip()
    desc = replace_discord_vars(str(payload.get("description") or ""), guild_name, username, member_count).strip()
    footer = replace_discord_vars(str(payload.get("footer") or ""), guild_name, username, member_count).strip()
    image = str(payload.get("image") or "").strip()
    color_hex = str(payload.get("color") or "#a1a1aa").lstrip("#")
    try:
        color_int = int(color_hex[:6], 16)
    except ValueError:
        color_int = 0xA1A1AA

    base_url = request.url_root.rstrip("/")
    icon_url = f"{base_url}/api/embed-icon/{icon_key}.png" if base_url.startswith("https://") else ""

    msg_body = {}
    if content:
        msg_body["content"] = content[:2000]

    if enabled:
        embed_obj = {"color": color_int}
        effective_title = title or module_title
        if effective_title:
            embed_obj["title"] = effective_title[:256]
        if icon_url:
            embed_obj["author"] = {"name": "NXRS", "icon_url": icon_url}
        if desc:
            embed_obj["description"] = desc[:4000]
        if footer:
            embed_obj["footer"] = {"text": footer[:2048]}
        if image.startswith(("http://", "https://")):
            embed_obj["image"] = {"url": image[:1000]}
        msg_body["embeds"] = [embed_obj]

    if not msg_body.get("content") and not msg_body.get("embeds"):
        return jsonify({"error": "Nachricht oder Embed ist leer – bitte Text eingeben."}), 400

    res, err = discord_bot_request("POST", f"/channels/{channel_id}/messages", msg_body)
    if err and "author" in msg_body.get("embeds", [{}])[0]:
        del msg_body["embeds"][0]["author"]
        res, err = discord_bot_request("POST", f"/channels/{channel_id}/messages", msg_body)
    if err:
        return jsonify({"error": f"Konnte Embed nicht senden: {err}"}), 502

    return jsonify({"ok": True, "message_id": (res or {}).get("id")})


DASHBOARD_HTML = """<!doctype html>
<html lang="de"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="theme-color" content="#09090b"><title>NXRS | 96-Module All-in-One Dashboard</title>
<style>
:root{
  color-scheme:dark;
  --bg:#09090b;
  --sidebar:rgba(18,18,21,.95);
  --panel:rgba(28,28,32,.90);
  --input:rgba(14,14,17,.96);
  --line:rgba(255,255,255,.15);
  --line-strong:rgba(255,255,255,.34);
  --text:#ffffff;
  --muted:#d4d4d8;
  --accent:#52525b;
  --accent2:#27272a;
  --accent-bright:#ffffff;
  --accent-soft:rgba(255,255,255,.12);
  --green:#ffffff;
  --yellow:#e4e4e7;
  --red:#f4f4f5;
  --radius:16px;
}
*{box-sizing:border-box}
body{margin:0;min-height:100vh;background:var(--bg);color:var(--text);font:14px Inter,ui-sans-serif,system-ui,-apple-system,"Segoe UI",sans-serif;overflow-x:hidden;position:relative}
button,input,select,textarea{font:inherit}
a{color:inherit;text-decoration:none}
[hidden]{display:none!important}

.space-bg{
  position:fixed;inset:0;z-index:0;pointer-events:none;overflow:hidden;
  background:
    radial-gradient(circle at 78% 14%,rgba(161,161,170,.14),transparent 44%),
    radial-gradient(circle at 16% 80%,rgba(82,82,91,.16),transparent 50%),
    linear-gradient(135deg,#27272a 0%,#18181b 45%,#09090b 100%);
}
.space-vignette{
  position:fixed;inset:0;z-index:0;pointer-events:none;
  background:linear-gradient(180deg,rgba(9,9,11,.25) 0%,rgba(9,9,11,.82) 100%);
}

.layout{position:relative;z-index:1;display:grid;grid-template-columns:288px minmax(0,1fr);min-height:100vh}

.role-svg-badge{
  width:28px;height:28px;border-radius:8px;
  display:inline-flex;align-items:center;justify-content:center;flex-shrink:0;
  background:linear-gradient(145deg,#3f3f46 0%,#18181b 100%);
  border:1px solid rgba(255,255,255,.22);
  color:#ffffff;
  box-shadow:0 4px 10px rgba(0,0,0,.55),inset 0 1px 1px rgba(255,255,255,.15);
  transition:.15s;
}
.role-svg-badge svg{
  width:15px;height:15px;stroke:currentColor;fill:none;stroke-width:2.1;stroke-linecap:round;stroke-linejoin:round;
}
.role-svg-badge.lg{width:38px;height:38px;border-radius:10px}
.role-svg-badge.lg svg{width:20px;height:20px}
.nav-btn:hover .role-svg-badge,.nav-btn.active .role-svg-badge{
  border-color:rgba(255,255,255,.65);
  transform:scale(1.04);
}

.tile-green,.tile-red,.tile-blue,.tile-purple,.tile-gold,.tile-cyan,.tile-pink,.tile-orange{
  --tile-color:#ffffff;border-color:rgba(255,255,255,.25)
}

.sidebar{
  position:sticky;top:0;height:100vh;padding:18px 14px;
  border-right:1px solid var(--line);
  background:var(--sidebar);
  backdrop-filter:blur(20px) saturate(135%);
  display:flex;flex-direction:column;overflow-y:auto
}
.sidebar::-webkit-scrollbar{width:5px}
.sidebar::-webkit-scrollbar-thumb{background:rgba(255,255,255,.28);border-radius:10px}
.brand{display:flex;align-items:center;gap:12px;padding:6px 10px 14px;font-size:20px;font-weight:850;letter-spacing:-.4px}
.brand-mark{position:relative;width:34px;height:34px;display:grid;place-items:center;border-radius:11px;background:linear-gradient(135deg,#52525b,#18181b);color:#fff;font-weight:900;border:1px solid rgba(255,255,255,.25);box-shadow:0 6px 20px rgba(0,0,0,.45);overflow:hidden}
.brand-mark img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}
.plan-chip{margin-left:auto;padding:3px 8px;border-radius:999px;font-size:10px;font-weight:800;letter-spacing:.5px;border:1px solid var(--line-strong);background:rgba(255,255,255,.08);color:#ffffff}
.plan-chip.premium{background:rgba(255,255,255,.20);color:#ffffff;border-color:rgba(255,255,255,.6)}

.mode-switch{display:grid;grid-template-columns:1fr 1fr;gap:4px;padding:4px;margin:0 4px 12px;border:1px solid var(--line);border-radius:11px;background:rgba(9,9,11,.92)}
.mode-switch-btn{padding:7px 8px;border:0;border-radius:8px;background:transparent;color:var(--muted);font-size:11.5px;font-weight:750;cursor:pointer;transition:.14s}
.mode-switch-btn.active{background:linear-gradient(135deg,#52525b,#27272a);color:#fff;font-weight:850;border:1px solid rgba(255,255,255,.25)}

.server-control{position:relative;margin:0 4px 12px}
.server-toggle{width:100%;display:flex;align-items:center;gap:10px;padding:9px 11px;border:1px solid var(--line);border-radius:11px;background:rgba(255,255,255,.05);color:var(--text);cursor:pointer;text-align:left;transition:.15s}
.server-toggle:hover{background:rgba(255,255,255,.12);border-color:var(--line-strong)}
.server-symbol{width:28px;height:28px;display:grid;place-items:center;border-radius:8px;background:var(--accent-soft);color:#ffffff;font-weight:800;font-size:12px;overflow:hidden}
.server-symbol img{width:100%;height:100%;object-fit:cover}
.server-meta{min-width:0;flex:1}
.server-meta small{display:block;color:var(--muted);font-size:9px;text-transform:uppercase;letter-spacing:.6px}
.server-meta strong{display:block;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:12px;margin-top:1px}
.chevron{color:var(--muted);transition:transform .15s}
.server-control.open .chevron{transform:rotate(180deg)}
.server-menu{position:absolute;z-index:20;top:calc(100% + 6px);left:0;right:0;max-height:280px;overflow:auto;padding:5px;border:1px solid var(--line-strong);border-radius:12px;background:rgba(24,24,27,.98);backdrop-filter:blur(18px);box-shadow:0 18px 38px rgba(0,0,0,.75)}
.server-option{width:100%;display:flex;align-items:center;gap:9px;padding:8px;border:0;border-radius:8px;background:transparent;color:var(--text);text-align:left;cursor:pointer;font-size:12px}
.server-option:hover{background:var(--accent-soft)}
.server-option img,.server-option .guild-fallback{width:26px;height:26px;border-radius:50%;object-fit:cover}

.sidebar-search{margin:0 4px 10px}
.sidebar-search input{width:100%;padding:8px 11px;border:1px solid var(--line);border-radius:9px;background:rgba(14,14,17,.9);color:var(--text);font-size:12px;outline:none}
.sidebar-search input:focus{border-color:#ffffff}

.nav-section-title{margin:13px 10px 5px;color:#d4d4d8;text-transform:uppercase;letter-spacing:1.1px;font-size:10px;font-weight:800}
.nav{display:grid;gap:3px}
.nav-btn{width:100%;display:flex;align-items:center;gap:10px;padding:7px 10px;border:0;border-radius:10px;background:transparent;color:#ffffff;cursor:pointer;text-align:left;font-size:12px;font-weight:600;transition:.14s}
.nav-btn:hover{background:rgba(255,255,255,.10);color:#fff}
.nav-btn.active{background:linear-gradient(90deg,rgba(82,82,91,.55),rgba(39,39,42,.20));color:#fff;box-shadow:inset 2px 0 0 #ffffff}
.nav-badge{margin-left:auto;width:7px;height:7px;border-radius:50%;background:#ffffff;box-shadow:0 0 8px #ffffff;flex-shrink:0}

.sidebar-spacer{flex:1;min-height:16px}
.sidebar-footer{border-top:1px solid var(--line);padding-top:12px;margin-top:8px;display:grid;gap:6px}
.profile{display:flex;align-items:center;gap:10px;padding:6px 8px;border-radius:10px}
.profile-avatar{width:32px;height:32px;border-radius:50%;display:grid;place-items:center;background:linear-gradient(145deg,#52525b,#27272a);border:1px solid rgba(255,255,255,.25);color:#fff;font-weight:850;font-size:13px}
.profile-info{min-width:0;flex:1}
.profile-name{font-size:12.5px;font-weight:700;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.profile-sub{font-size:10px;color:var(--muted)}

.main{min-width:0;padding:0 34px 48px}
.topbar{height:66px;display:flex;align-items:center;justify-content:space-between;border-bottom:1px solid var(--line);gap:14px}
.breadcrumb{font-size:12px;color:var(--muted);display:flex;align-items:center;gap:8px}
.breadcrumb strong{color:#ffffff;font-weight:600}
.top-right{display:flex;align-items:center;gap:10px}
.prem-btn{
  display:inline-flex;align-items:center;gap:6px;padding:6px 12px;
  border:1px solid rgba(255,255,255,.32);border-radius:999px;
  background:rgba(255,255,255,.10);color:#ffffff;font-size:11.5px;font-weight:750;cursor:pointer
}
.prem-btn:hover{background:rgba(255,255,255,.20)}
.live{
  display:flex;align-items:center;gap:8px;padding:6px 12px;
  border:1px solid var(--line);border-radius:999px;
  background:rgba(24,24,27,.90);
  color:#ffffff;font-size:11px
}
.live-dot{width:7px;height:7px;border-radius:50%;background:#ffffff;box-shadow:0 0 10px #ffffff}

.content{max-width:1180px;margin:0 auto}

.hero-banner{
  position:relative;margin:22px 0 18px;padding:24px 26px;
  border-radius:18px;border:1px solid var(--line-strong);
  background:linear-gradient(135deg,rgba(39,39,42,.95) 0%,rgba(24,24,27,.96) 55%,rgba(9,9,11,.98) 100%);
  box-shadow:0 16px 40px rgba(0,0,0,.55);
  display:flex;align-items:flex-start;justify-content:space-between;gap:18px;overflow:hidden;
}
.hero-title-wrap{border-left:3px solid #ffffff;padding-left:16px}
.hero-title{margin:0;font-size:28px;font-weight:850;letter-spacing:-.6px;color:#fff}
.hero-sub{margin:5px 0 0;color:var(--muted);font-size:13.5px}
.hero-right{display:flex;align-items:center;gap:10px;flex-wrap:wrap;z-index:1}
.server-pill-badge{
  display:inline-flex;align-items:center;gap:8px;padding:7px 14px;
  border-radius:999px;border:1px solid rgba(255,255,255,.28);
  background:rgba(255,255,255,.10);color:#ffffff;font-size:12px;font-weight:700;
}
.server-pill-badge .dot{width:8px;height:8px;border-radius:50%;background:#ffffff;box-shadow:0 0 8px #ffffff}
.hero-icon-btn{
  width:34px;height:34px;border-radius:9px;border:1px solid var(--line);
  background:rgba(255,255,255,.08);color:#ffffff;
  display:inline-flex;align-items:center;justify-content:center;cursor:pointer;transition:.15s;
}
.hero-icon-btn:hover{border-color:var(--line-strong);background:rgba(255,255,255,.18)}
.hero-icon-btn svg{width:16px;height:16px;stroke:currentColor;fill:none;stroke-width:2}

.kpi-strip{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:14px;margin-bottom:18px}
.stat-box{
  padding:16px 18px;border-radius:16px;
  border:1px solid var(--line);
  background:linear-gradient(155deg,rgba(39,39,42,.92),rgba(17,17,20,.94));
  box-shadow:0 12px 28px rgba(0,0,0,.46),inset 0 1px 0 rgba(255,255,255,.10);
}
.stat-box.accent-card{
  border-color:rgba(255,255,255,.38);
  background:linear-gradient(155deg,rgba(82,82,91,.92),rgba(17,17,20,.95));
}
.stat-top{display:flex;align-items:center;gap:14px}
.stat-icon{
  width:42px;height:42px;border-radius:12px;
  display:grid;place-items:center;flex-shrink:0;
  background:linear-gradient(145deg,#3f3f46 0%,#18181b 100%);
  border:1px solid rgba(255,255,255,.22);color:#ffffff;
}
.stat-icon svg{width:20px;height:20px;stroke:currentColor;fill:none;stroke-width:2}
.stat-num{font-size:24px;font-weight:850;line-height:1.1;letter-spacing:-.5px;color:#fff}
.stat-sub-row{display:flex;align-items:center;justify-content:space-between;gap:8px;margin-top:5px}
.stat-label{font-size:12.5px;color:var(--muted);font-weight:500}
.pct-up,.pct-down,.pct-neutral{font-size:11.5px;font-weight:750;color:#ffffff}

.panel{
  padding:20px 22px;border:1px solid var(--line);border-radius:var(--radius);
  background:linear-gradient(145deg,rgba(39,39,42,.90),rgba(24,24,27,.92) 55%,rgba(9,9,11,.96));
  box-shadow:0 14px 36px rgba(0,0,0,.55),inset 0 1px 0 rgba(255,255,255,.08);
  margin-bottom:18px;
}
.panel-head{display:flex;align-items:center;justify-content:space-between;gap:14px;margin-bottom:16px;flex-wrap:wrap}
.panel-title-wrap{display:flex;align-items:center;gap:11px}
.panel-title{margin:0;font-size:16px;font-weight:750;display:flex;align-items:center;gap:9px}
.panel-desc{margin:4px 0 0;color:var(--muted);font-size:12px;line-height:1.5}

.quick-grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px}
.quick-btn{
  display:flex;flex-direction:column;align-items:center;justify-content:center;gap:8px;
  padding:14px 8px;border-radius:12px;border:1px solid var(--line);
  background:rgba(17,17,20,.90);color:#ffffff;cursor:pointer;font-size:12px;font-weight:650;transition:.14s;
}
.quick-btn:hover{border-color:var(--line-strong);background:rgba(255,255,255,.10);transform:translateY(-2px)}

.progress-track{height:8px;border-radius:999px;background:rgba(255,255,255,.14);overflow:hidden;margin:14px 0 18px}
.progress-fill{height:100%;background:linear-gradient(90deg,#71717a,#ffffff);border-radius:999px;transition:width .35s ease}

.cat-status-grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px}
.cat-pill{
  padding:11px 14px;border:1px solid var(--line);border-radius:11px;
  background:rgba(17,17,20,.90);
  display:flex;align-items:center;justify-content:space-between;font-size:12px
}
.cat-pill strong{color:#ffffff;font-weight:750}

.status-pills{display:flex;flex-wrap:wrap;gap:9px}
.pill-tag{
  display:inline-flex;align-items:center;gap:7px;padding:7px 12px;
  border:1px solid var(--line);border-radius:999px;
  background:rgba(17,17,20,.90);
  font-size:11px;font-weight:700;letter-spacing:.4px;color:#ffffff
}
.pill-dot{width:7px;height:7px;border-radius:50%;background:#ffffff}
.pill-dot.warn,.pill-dot.bad{background:#d4d4d8}

.guild-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:15px}
.guild-card{
  position:relative;min-height:185px;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:14px;padding:18px;
  border:1px solid var(--line);border-radius:15px;
  background:linear-gradient(155deg,rgba(63,63,70,.72),rgba(17,17,20,.94));
  cursor:pointer;transition:.16s
}
.guild-card:hover{transform:translateY(-3px);border-color:var(--line-strong);background:linear-gradient(155deg,rgba(82,82,91,.85),rgba(24,24,27,.95))}
.guild-card img,.guild-avatar{width:64px;height:64px;border-radius:50%;object-fit:cover}
.guild-avatar{display:grid;place-items:center;background:#27272a;border:1px solid rgba(255,255,255,.28);color:#ffffff;font-size:20px;font-weight:800}
.guild-name{max-width:100%;padding:7px 14px;border-radius:9px;background:rgba(255,255,255,.12);color:#ffffff;text-align:center;overflow-wrap:anywhere;font-weight:650;font-size:13px}
.guild-status{position:absolute;top:12px;right:12px;padding:4px 8px;border-radius:999px;background:rgba(255,255,255,.16);color:#ffffff;font-size:10px;font-weight:700}
.guild-placeholder{min-height:180px;display:grid;place-items:center;border:1px dashed rgba(255,255,255,.28);border-radius:15px;color:var(--muted);font-size:13px}

.button{display:inline-flex;align-items:center;justify-content:center;gap:8px;min-height:38px;padding:0 16px;border:1px solid rgba(255,255,255,.25);border-radius:10px;background:linear-gradient(135deg,#52525b,#27272a);color:#fff;font-size:12.5px;font-weight:850;cursor:pointer;transition:.15s;box-shadow:0 4px 14px rgba(0,0,0,.35)}
.button:hover{filter:brightness(1.12);transform:translateY(-1px)}
.button:disabled{opacity:.55;cursor:not-allowed;transform:none}
.button.secondary{border-color:var(--line);background:rgba(255,255,255,.08);color:#ffffff;font-weight:700;box-shadow:none}
.button.danger{border-color:rgba(255,255,255,.25);background:rgba(24,24,27,.95);color:#ffffff;box-shadow:none}
.button.send-btn{border-color:rgba(255,255,255,.32);background:linear-gradient(135deg,#3f3f46,#18181b);color:#fff}
.button.sm{min-height:30px;padding:0 11px;font-size:11.5px}

.fields{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:15px}
.field.full{grid-column:1/-1}
.field label{display:block;margin:0 0 7px;color:#ffffff;font-weight:700;font-size:11px;text-transform:uppercase;letter-spacing:.5px}
.field input,.field select,.field textarea{
  width:100%;min-height:44px;border:1px solid var(--line);border-radius:11px;
  background:var(--input);color:#ffffff;padding:10px 13px;outline:none;font-size:13px;transition:.15s
}
.field textarea{min-height:82px;resize:vertical}
.field input:focus,.field select:focus,.field textarea:focus{border-color:#ffffff;box-shadow:0 0 0 3px rgba(255,255,255,.12)}

.sub-helper-box{
  margin-bottom:18px;padding:16px;border:1px solid var(--line-strong);border-radius:13px;
  background:rgba(17,17,20,.92);
}
.sub-helper-title{font-size:13px;font-weight:800;color:#ffffff;margin-bottom:10px;display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap}
.chip-row{display:flex;flex-wrap:wrap;gap:6px;margin-top:8px}
.ph-chip{padding:4px 9px;border:1px solid var(--line-strong);border-radius:6px;background:rgba(255,255,255,.12);color:#ffffff;font-size:11px;font-family:monospace;cursor:pointer}
.ph-chip:hover{background:#52525b;color:#fff}
.item-row{display:flex;align-items:center;justify-content:space-between;gap:10px;padding:9px 12px;border:1px solid var(--line);border-radius:9px;background:rgba(255,255,255,.04);margin-top:8px;font-size:12.5px}
.backup-ch-pill{display:inline-block;margin:2px 4px 2px 0;padding:2px 7px;border-radius:6px;background:rgba(255,255,255,.10);border:1px solid rgba(255,255,255,.22);font-size:11px;color:#ffffff}

.ch-picker,.role-picker{position:relative}
.ch-trigger,.role-trigger{
  width:100%;min-height:44px;display:flex;align-items:center;justify-content:space-between;gap:10px;padding:9px 13px;
  border:1px solid var(--line);border-radius:11px;
  background:linear-gradient(180deg,rgba(39,39,42,.92),rgba(17,17,20,.94));
  color:#ffffff;cursor:pointer;text-align:left;transition:.15s
}
.ch-trigger:hover,.role-trigger:hover{border-color:var(--line-strong)}
.ch-trigger.open,.role-trigger.open{border-color:#ffffff;box-shadow:0 0 0 3px rgba(255,255,255,.14)}
.ch-trigger-left,.role-trigger-left{display:flex;align-items:center;gap:9px;min-width:0;flex:1}
.ch-hash{width:24px;height:24px;border-radius:7px;background:rgba(255,255,255,.14);color:#ffffff;display:grid;place-items:center;font-weight:800;font-size:13px;flex-shrink:0}
.role-dot{width:12px;height:12px;border-radius:50%;background:#ffffff;flex-shrink:0}
.ch-trigger.empty .ch-hash,.role-trigger.empty .role-dot{background:rgba(255,255,255,.12);color:var(--muted)}
.ch-name,.role-name{font-weight:600;font-size:13px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.ch-trigger.empty .ch-name,.role-trigger.empty .role-name{color:var(--muted);font-weight:500}
.ch-cat-badge{padding:2px 7px;border-radius:6px;background:rgba(255,255,255,.12);color:var(--muted);font-size:10px;font-weight:600;white-space:nowrap}
.ch-arrow,.role-arrow{color:var(--muted);font-size:12px;transition:transform .15s}
.ch-trigger.open .ch-arrow,.role-trigger.open .role-arrow{transform:rotate(180deg)}

.ch-dropdown,.role-dropdown{position:absolute;z-index:35;top:calc(100% + 6px);left:0;right:0;border:1px solid var(--line-strong);border-radius:13px;background:rgba(24,24,27,.98);backdrop-filter:blur(20px);box-shadow:0 20px 45px rgba(0,0,0,.80);overflow:hidden}
.ch-search-box,.role-search-box{padding:9px;border-bottom:1px solid var(--line);background:rgba(9,9,11,.94)}
.ch-search-box input,.role-search-box input{width:100%;min-height:34px;padding:6px 10px;border:1px solid var(--line);border-radius:8px;background:rgba(9,9,11,.96);color:var(--text);font-size:12px}
.ch-list,.role-list{max-height:230px;overflow-y:auto;padding:6px}
.ch-group-label{padding:7px 9px 4px;font-size:10px;font-weight:800;letter-spacing:.8px;text-transform:uppercase;color:#d4d4d8}
.ch-option,.role-option{width:100%;display:flex;align-items:center;justify-content:space-between;gap:8px;padding:8px 10px;border:0;border-radius:8px;background:transparent;color:#ffffff;cursor:pointer;text-align:left;font-size:12.5px}
.ch-option:hover,.role-option:hover{background:rgba(255,255,255,.14);color:#fff}
.ch-option.selected,.role-option.selected{background:rgba(255,255,255,.22);color:#fff;font-weight:700}
.ch-option-left,.role-option-left{display:flex;align-items:center;gap:8px;min-width:0}
.ch-option-hash{color:var(--muted);font-weight:800}
.ch-check{color:#ffffff;font-weight:800;font-size:12px}
.ch-clear{color:var(--muted)}

.embed-builder-wrap{margin-top:24px;padding-top:22px;border-top:1px solid var(--line)}
.embed-builder-head{display:flex;align-items:center;justify-content:space-between;gap:12px;margin-bottom:14px;flex-wrap:wrap}
.embed-builder-title{display:flex;align-items:center;gap:9px;font-size:14.5px;font-weight:800;flex-wrap:wrap}
.embed-badge{padding:3px 8px;border-radius:6px;background:var(--accent-soft);color:#ffffff;font-size:10px;font-weight:800;letter-spacing:.6px;text-transform:uppercase}
.embed-actions-top{display:flex;align-items:center;gap:12px;flex-wrap:wrap}
.embed-toggle-row{display:flex;align-items:center;gap:8px;font-size:12px;color:var(--muted);cursor:pointer}
.embed-toggle-row input{accent-color:#ffffff;width:16px;height:16px;cursor:pointer}

.embed-grid{display:grid;grid-template-columns:1.05fr 0.95fr;gap:18px;align-items:start}
.embed-form-card{padding:16px;border:1px solid var(--line);border-radius:13px;background:rgba(17,17,20,.90);display:grid;gap:12px}
.embed-row-2{display:grid;grid-template-columns:1fr 110px;gap:10px}
.embed-field label{display:block;margin-bottom:5px;font-size:10.5px;font-weight:700;text-transform:uppercase;letter-spacing:.5px;color:#ffffff}
.embed-field input[type="text"],.embed-field textarea{width:100%;min-height:38px;padding:8px 11px;border:1px solid var(--line);border-radius:9px;background:rgba(9,9,11,.94);color:#ffffff;font-size:12.5px;outline:none}
.embed-field textarea{min-height:74px;resize:vertical}
.color-input-wrap{display:flex;align-items:center;gap:6px;height:38px;padding:4px 8px;border:1px solid var(--line);border-radius:9px;background:rgba(9,9,11,.94)}
.color-input-wrap input[type="color"]{width:26px;height:26px;border:0;background:transparent;padding:0;cursor:pointer}
.color-input-wrap span{font-size:11px;color:var(--muted);font-family:monospace}
.var-chips{display:flex;flex-wrap:wrap;gap:6px}
.var-chip{padding:4px 8px;border:1px solid var(--line);border-radius:6px;background:rgba(255,255,255,.08);color:#ffffff;font-size:11px;cursor:pointer}
.var-chip:hover{border-color:var(--line-strong);color:#fff}

.dc-preview-box{border:1px solid rgba(255,255,255,.20);border-radius:13px;background:rgba(17,17,20,.96);padding:16px;font-family:"gg sans","Noto Sans","Helvetica Neue",Helvetica,Arial,sans-serif;color:#ffffff}
.dc-preview-label{font-size:10px;font-weight:800;letter-spacing:.8px;text-transform:uppercase;color:#d4d4d8;margin-bottom:12px;display:flex;align-items:center;justify-content:space-between}
.dc-msg{display:flex;gap:14px;align-items:flex-start}
.dc-avatar{position:relative;width:40px;height:40px;border-radius:50%;background:linear-gradient(135deg,#52525b,#27272a);border:1px solid rgba(255,255,255,.25);display:grid;place-items:center;color:#fff;font-weight:900;font-size:16px;flex-shrink:0;overflow:hidden}
.dc-avatar img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}
.dc-body{min-width:0;flex:1}
.dc-header{display:flex;align-items:center;gap:6px;margin-bottom:4px}
.dc-bot-name{font-weight:600;font-size:15px;color:#ffffff}
.dc-bot-tag{background:#3f3f46;color:#fff;border:1px solid rgba(255,255,255,.25);font-size:10px;font-weight:700;padding:1px 5px;border-radius:4px;line-height:1.3}
.dc-time{font-size:11.5px;color:#d4d4d8}
.dc-content{font-size:14px;line-height:1.38;color:#ffffff;white-space:pre-wrap;word-break:break-word;margin-bottom:6px}
.dc-mention{background:rgba(255,255,255,.18);color:#ffffff;padding:0 3px;border-radius:3px;font-weight:500}
.dc-embed{display:flex;max-width:460px;background:#18181b;border-radius:12px;border:1px solid rgba(255,255,255,.25);padding:14px 16px;gap:12px}
.dc-embed-inner{min-width:0;flex:1}
.dc-embed-author{display:flex;align-items:center;gap:7px;font-size:15px;font-weight:700;color:#ffffff;margin-bottom:8px}
.dc-embed-author-icon{display:inline-flex;align-items:center;justify-content:center;width:24px;height:24px;border-radius:7px;background:linear-gradient(145deg,#3f3f46,#18181b);border:1px solid rgba(255,255,255,.25);color:#ffffff}
.dc-embed-author-icon svg{width:13px;height:13px;stroke:currentColor;fill:none;stroke-width:2.2}
.dc-embed-title{font-size:14.5px;font-weight:700;color:#ffffff;margin-bottom:6px;word-break:break-word}
.dc-embed-desc{font-size:13.5px;line-height:1.42;color:#ffffff;white-space:pre-wrap;word-break:break-word}
.dc-embed-image{margin-top:12px;max-width:100%;max-height:180px;border-radius:8px;object-fit:cover;display:block}
.dc-embed-footer{margin-top:10px;font-size:11.5px;color:#d4d4d8}

.save-row{display:flex;align-items:center;justify-content:space-between;gap:12px;margin-top:20px;padding-top:16px;border-top:1px solid var(--line)}
#save-message,#guild-message{min-height:16px;color:var(--muted);font-size:12px}

.modal-backdrop{position:fixed;inset:0;z-index:100;background:rgba(9,9,11,.88);backdrop-filter:blur(8px);display:flex;align-items:center;justify-content:center;padding:20px}
.modal-box{max-width:500px;width:100%;padding:24px;border-radius:18px;border:1px solid var(--line-strong);background:linear-gradient(160deg,#27272a,#09090b);box-shadow:0 24px 60px rgba(0,0,0,.82)}
.modal-box h3{margin:0 0 10px;font-size:19px}
.legal-scroll{max-height:145px;overflow-y:auto;padding:12px;border-radius:10px;border:1px solid var(--line);background:rgba(9,9,11,.90);font-size:12px;color:var(--muted);line-height:1.5;margin:12px 0}

.toast{position:fixed;right:22px;bottom:22px;max-width:min(360px,calc(100vw - 32px));padding:12px 16px;border:1px solid var(--line-strong);border-radius:12px;background:rgba(24,24,27,.98);backdrop-filter:blur(16px);color:#ffffff;font-size:12px;font-weight:600;box-shadow:0 12px 30px rgba(0,0,0,.65);opacity:0;transform:translateY(8px);transition:.2s;z-index:80}
.toast.show{opacity:1;transform:translateY(0)}

@media(max-width:1120px){.kpi-strip{grid-template-columns:repeat(2,minmax(0,1fr))}.embed-grid{grid-template-columns:1fr}.cat-status-grid{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media(max-width:780px){.layout{grid-template-columns:1fr}.sidebar{position:static;height:auto;border-right:0;border-bottom:1px solid var(--line)}.main{padding:0 18px 34px}.fields,.guild-grid,.cat-status-grid,.quick-grid{grid-template-columns:1fr 1fr}.hero-banner{flex-direction:column}}
</style></head>
<body>
<div class="space-bg" aria-hidden="true"></div>
<div class="space-vignette" aria-hidden="true"></div>

<div class="modal-backdrop" id="agb-modal" hidden>
  <div class="modal-box">
    <h3>Willkommen bei NXRS — AGB &amp; Datenschutz</h3>
    <p style="margin:0;color:var(--muted);font-size:13px">Bitte bestätige vor der Nutzung des NXRS Dashboards unsere Nutzungsbedingungen und Datenschutzrichtlinien.</p>
    <div class="legal-scroll">
      <strong>1. Geltungsbereich:</strong> NXRS bietet 96 Verwaltungs-, Sicherheits-, Community-, Musik-, Ticket-, Team- und Backup-Module für Discord-Server.<br><br>
      <strong>2. Datenschutz (DSGVO):</strong> Gespeichert werden ausschließlich für den Bot-Betrieb erforderliche Server-, Kanal-, Rollen- und Nutzer-IDs.<br><br>
      <strong>3. Backups &amp; Fair-Use:</strong> Server-Backups dürfen ausschließlich zur Wiederherstellung eigener Discord-Server verwendet werden.
    </div>
    <label style="display:flex;align-items:center;gap:9px;font-size:12.5px;margin-bottom:16px;cursor:pointer">
      <input type="checkbox" id="agb-accept-check" style="width:16px;height:16px;accent-color:#ffffff">
      <span>Ich habe die AGB &amp; Datenschutzerklärung gelesen und akzeptiere sie.</span>
    </label>
    <button type="button" class="button" style="width:100%" id="agb-confirm-btn">Akzeptieren &amp; Dashboard öffnen</button>
  </div>
</div>

<div class="modal-backdrop" id="premium-modal" hidden>
  <div class="modal-box">
    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px">
      <h3>NXRS PRO Verwaltung</h3>
      <button type="button" class="button secondary sm" id="close-premium-btn">✕</button>
    </div>
    <p style="margin:0 0 12px;color:var(--muted);font-size:12.5px">
      Mit <strong>NXRS PRO</strong> erhältst du bis zu <strong>10 Server-Backups</strong> (statt 1), erweiterte Automatisierungen und Prioritäts-Support.
    </p>
    <div class="field" style="margin-bottom:12px">
      <label>NXRS-PRO-Key einlösen</label>
      <div style="display:flex;gap:8px">
        <input type="text" id="premium-key-input" placeholder="NXRS-XXXX-XXXX-2026">
        <button type="button" class="button" id="redeem-premium-btn">Einlösen</button>
      </div>
    </div>
    <div class="item-row">
      <span>NXRS-PRO-Status direkt für diesen Server umschalten</span>
      <button type="button" class="button secondary sm" id="toggle-premium-direct-btn">Umschalten</button>
    </div>
  </div>
</div>

<div class="layout">
  <aside class="sidebar">
    <a class="brand" href="{{ url_for('index') }}">
      <span class="brand-mark"><span>N</span><img src="/media/logo.jpg" alt="NXRS" onerror="this.remove()"></span>
      <span>NXRS</span>
      <span class="plan-chip" id="sidebar-plan-chip">FREE</span>
    </a>

    <div class="mode-switch" id="dashboard-mode-switch" hidden>
      <button type="button" class="mode-switch-btn active" data-dash-mode="server">Server (80)</button>
      <button type="button" class="mode-switch-btn" data-dash-mode="team">Team (16)</button>
    </div>

    <div class="server-control" id="server-control">
      <button class="server-toggle" id="server-toggle" type="button" aria-expanded="false">
        <span class="server-symbol" id="selected-server-icon">◎</span>
        <span class="server-meta"><small>Aktiver Server</small><strong id="selected-server-label">Server auswählen</strong></span>
        <span class="chevron">⌄</span>
      </button>
      <div class="server-menu" id="server-menu" hidden></div>
    </div>

    <div class="sidebar-search" id="sidebar-search-wrap" hidden>
      <input type="search" id="module-search" placeholder="Alle 96 Module durchsuchen…">
    </div>

    <div id="global-nav-section">
      <div class="nav-section-title">Navigation</div>
      <nav class="nav">
        <button class="nav-btn active" type="button" id="nav-servers-btn"><span class="role-svg-badge tile-blue" data-role-icon="servers"></span><span>Server wählen</span></button>
      </nav>
    </div>

    <div id="guild-nav-section" hidden>
      <div class="nav-section-title">Allgemein</div>
      <nav class="nav" id="general-nav">
        <button class="nav-btn active" type="button" data-view="overview"><span class="role-svg-badge tile-gold" data-role-icon="overview"></span><span>Übersicht</span></button>
        <button class="nav-btn" type="button" data-view="setup"><span class="role-svg-badge tile-cyan" data-role-icon="setup"></span><span>Setup &amp; Status</span></button>
      </nav>
      <div id="dynamic-module-nav"></div>
    </div>

    <div class="sidebar-spacer"></div>

    <div class="sidebar-footer">
      <button class="nav-btn" id="sidebar-agb-btn" type="button"><span class="role-svg-badge tile-green" data-role-icon="shield"></span><span>AGB &amp; Datenschutz</span></button>
      <button class="nav-btn" id="sidebar-back-servers" type="button" hidden><span class="role-svg-badge tile-blue" data-role-icon="arrow_left"></span><span>Zurück zu den Servern</span></button>
      {% if logged_in %}<a class="nav-btn" href="{{ url_for('logout') }}"><span class="role-svg-badge tile-red" data-role-icon="cross"></span><span>Abmelden</span></a>{% endif %}
      <div class="profile">
        <div class="profile-avatar">{% if logged_in %}{{ username[:1]|upper }}{% else %}N{% endif %}</div>
        <div class="profile-info">
          <div class="profile-name">{% if logged_in %}{{ username }}{% else %}<a href="{{ url_for('login') }}">Mit Discord anmelden</a>{% endif %}</div>
          <div class="profile-sub">96 Module · Control Center</div>
        </div>
      </div>
    </div>
  </aside>

  <main class="main">
    <header class="topbar">
      <div class="breadcrumb">Workspace <span>/</span> <strong id="breadcrumb-title">Serverauswahl</strong></div>
      <div class="top-right">
        <button type="button" class="prem-btn" id="open-premium-btn">✦ NXRS PRO</button>
        <div class="live"><span class="live-dot"></span><span id="top-status">Live · 5s aktiv</span></div>
      </div>
    </header>

    <div class="content">
      <div class="hero-banner">
        <div class="hero-title-wrap">
          <h1 class="hero-title" id="hero-title">Willkommen bei NXRS!</h1>
          <p class="hero-sub" id="hero-sub">Dein All-in-One Discord Bot &amp; Dashboard mit 96 Modulen</p>
        </div>
        <div class="hero-right">
          <span class="server-pill-badge"><span class="dot"></span><span id="hero-connection-label">Server verbunden</span></span>
          <button class="hero-icon-btn" type="button" id="sync-now-btn" title="Live synchronisieren">
            <svg viewBox="0 0 24 24"><path d="M21 12a9 9 0 0 0-9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/><path d="M3 3v5h5"/><path d="M3 12a9 9 0 0 0 9 9 9.75 9.75 0 0 0 6.74-2.74L21 16"/><path d="M16 16h5v5"/></svg>
          </button>
          {% if not logged_in %}<a class="button" href="{{ url_for('login') }}">Mit Discord anmelden</a>{% endif %}
        </div>
      </div>

      <section class="panel" id="servers-panel">
        <div class="panel-head">
          <div>
            <h2 class="panel-title">Deine Server</h2>
            <p class="panel-desc">Wähle einen Discord-Server aus, um alle {{ field_groups|length }} Module zu verwalten.</p>
          </div>
          <span class="pill-tag" id="guild-count-label"></span>
        </div>
        <p id="guild-message">Server werden geladen…</p>
        <div class="guild-grid" id="guild-grid"></div>
      </section>

      <section id="overview-panel" hidden>
        <div class="kpi-strip">
          <div class="stat-box">
            <div class="stat-top">
              <div class="stat-icon tile-cyan" data-role-icon="hashtag"></div>
              <div>
                <div class="stat-num" id="kpi-channels">—</div>
                <div class="stat-sub-row">
                  <span class="stat-label">Kanäle</span>
                  <span class="pct-neutral" id="kpi-cat-badge">0 Kat.</span>
                </div>
              </div>
            </div>
          </div>

          <div class="stat-box">
            <div class="stat-top">
              <div class="stat-icon tile-gold" data-role-icon="user"></div>
              <div>
                <div class="stat-num" id="kpi-members">—</div>
                <div class="stat-sub-row">
                  <span class="stat-label">Mitglieder</span>
                  <span class="pct-up" id="kpi-join-pct">0.0% Join</span>
                </div>
              </div>
            </div>
          </div>

          <div class="stat-box">
            <div class="stat-top">
              <div class="stat-icon tile-purple" data-role-icon="star"></div>
              <div>
                <div class="stat-num" id="kpi-roles">—</div>
                <div class="stat-sub-row">
                  <span class="stat-label">Rollen</span>
                  <span class="pct-down" id="kpi-leave-pct">0.0% Leave</span>
                </div>
              </div>
            </div>
          </div>

          <div class="stat-box accent-card">
            <div class="stat-top">
              <div class="stat-icon tile-green" data-role-icon="check"></div>
              <div>
                <div class="stat-num" id="kpi-modules-ratio">0/{{ field_groups|length }}</div>
                <div class="stat-sub-row">
                  <span class="stat-label">Module aktiv</span>
                  <span class="pct-up" id="kpi-bot-state">Online</span>
                </div>
              </div>
            </div>
          </div>
        </div>

        <div class="panel">
          <div class="panel-head">
            <h2 class="panel-title"><span class="role-svg-badge tile-gold" data-role-icon="target"></span><span>Schnellzugriff</span></h2>
          </div>
          <div class="quick-grid">
            <button class="quick-btn" type="button" data-quick="welcome">
              <span class="role-svg-badge tile-green" data-role-icon="check"></span>
              <span>Willkommen</span>
            </button>
            <button class="quick-btn" type="button" data-quick="tickets">
              <span class="role-svg-badge tile-red" data-role-icon="pin"></span>
              <span>Tickets</span>
            </button>
            <button class="quick-btn" type="button" data-quick="antinuke">
              <span class="role-svg-badge tile-orange" data-role-icon="shield"></span>
              <span>Anti-Nuke</span>
            </button>
            <button class="quick-btn" type="button" data-quick="backup">
              <span class="role-svg-badge tile-cyan" data-role-icon="refresh"></span>
              <span>Backups</span>
            </button>
          </div>
        </div>

        <div class="panel">
          <div class="panel-head">
            <div>
              <h2 class="panel-title">Modul-Fortschritt nach Kategorie (96 Module)</h2>
              <p class="panel-desc" id="module-status-summary">0 von {{ field_groups|length }} Modulen aktiv eingerichtet</p>
            </div>
            <button class="button secondary" type="button" id="overview-manage-btn">Module öffnen</button>
          </div>
          <div class="progress-track"><div class="progress-fill" id="module-progress-bar" style="width:0%"></div></div>
          <div class="cat-status-grid" id="category-status-grid"></div>
        </div>
      </section>

      <section id="setup-panel" hidden>
        <div class="panel">
          <div class="panel-head">
            <div>
              <h2 class="panel-title">System- &amp; Verbindungsstatus</h2>
              <p class="panel-desc">Überprüfe OAuth-Anmeldung, Sitzung und Administrator-Zugriff auf den Server.</p>
            </div>
            <button class="button secondary" type="button" id="setup-sync-now-btn">Jetzt synchronisieren</button>
          </div>
          <div class="status-pills">
            <span class="pill-tag"><i class="pill-dot" id="oauth-bullet"></i><span id="oauth-detail">OAuth Prüfung…</span></span>
            <span class="pill-tag"><i class="pill-dot warn" id="session-bullet"></i><span id="session-detail">Sitzung Prüfung…</span></span>
            <span class="pill-tag"><i class="pill-dot warn" id="guild-bullet"></i><span id="guild-detail">Server Wartet…</span></span>
          </div>
        </div>
        <div class="panel">
          <div class="panel-head">
            <div>
              <h2 class="panel-title">Server-ID &amp; Schnellinfo</h2>
              <p class="panel-desc">Technische Daten des aktuell ausgewählten Discord-Servers.</p>
            </div>
          </div>
          <div class="fields">
            <div class="field"><label>Server-Name</label><input id="setup-guild-name" type="text" readonly></div>
            <div class="field"><label>Server-ID</label><input id="setup-guild-id" type="text" readonly></div>
          </div>
        </div>
      </section>

      <section class="panel" id="module-panel" hidden>
        <div class="panel-head">
          <div class="panel-title-wrap">
            <span class="role-svg-badge lg" id="module-header-icon"></span>
            <div>
              <h2 class="panel-title" id="module-title">Modul</h2>
              <p class="panel-desc" id="module-description">Einstellungen für diesen Server anpassen.</p>
            </div>
          </div>
        </div>

        <form id="guild-settings">
          {% for group in field_groups %}
          <section class="module-fields" data-module="{{ group['id'] }}" hidden>

            {% if group['id'] == 'tickets' %}
            <div class="sub-helper-box">
              <div class="sub-helper-title">
                <span>Ticket-Panels verwalten &amp; Kanal-Platzhalter</span>
              </div>
              <div style="display:flex;gap:8px;flex-wrap:wrap">
                <input type="text" id="ticket-panel-name-inp" placeholder="Panel-Name (z. B. Support)" style="flex:1;min-width:160px;min-height:38px;border:1px solid var(--line);border-radius:9px;background:var(--input);color:var(--text);padding:0 11px">
                <input type="text" id="ticket-panel-ch-inp" placeholder="Channel (z. B. #tickets)" style="flex:1;min-width:160px;min-height:38px;border:1px solid var(--line);border-radius:9px;background:var(--input);color:var(--text);padding:0 11px">
                <button type="button" class="button sm" id="add-ticket-panel-btn">+ Panel hinzufügen</button>
              </div>
              <div id="ticket-panels-list"></div>
              <div style="margin-top:12px;font-size:11px;color:var(--muted)">Klicke auf einen Platzhalter, um ihn in den Ticket-Kanalnamen einzufügen:</div>
              <div class="chip-row" id="ticket-placeholder-chips">
                <button type="button" class="ph-chip" data-ph="%CASEID%">%CASEID%</button>
                <button type="button" class="ph-chip" data-ph="%TICKET_NUMBER%">%TICKET_NUMBER%</button>
                <button type="button" class="ph-chip" data-ph="%PREFIX%">%PREFIX%</button>
                <button type="button" class="ph-chip" data-ph="%USERNAME%">%USERNAME%</button>
                <button type="button" class="ph-chip" data-ph="%USER_ID%">%USER_ID%</button>
                <button type="button" class="ph-chip" data-ph="%USER_NICK_NAME%">%USER_NICK_NAME%</button>
                <button type="button" class="ph-chip" data-ph="%DISPLAY_NAME%">%DISPLAY_NAME%</button>
                <button type="button" class="ph-chip" data-ph="%EMOTE%">%EMOTE%</button>
              </div>
            </div>
            {% endif %}

            {% if group['id'] == 'birthdays' %}
            <div class="sub-helper-box">
              <div class="sub-helper-title">
                <span>Geburtstagsrolle direkt auf dem Discord-Server erstellen</span>
                <button type="button" class="button sm" id="create-bday-role-btn">Rolle auf Server erstellen</button>
              </div>
              <p style="margin:0;font-size:12px;color:var(--muted)">Erstellt automatisch die Rolle aus dem Feld „Neue Rolle erstellen (Name)“ direkt auf deinem Discord-Server und verknüpft sie.</p>
            </div>
            {% endif %}

            {% if group['id'] == 'backup' %}
            <div class="sub-helper-box">
              <div class="sub-helper-title">
                <span>Backups (Rollen, Channels &amp; Server-Einstellungen)</span>
                <span class="embed-badge" id="backup-limit-badge">1 / 1 Free</span>
              </div>
              <div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:10px">
                <input type="text" id="new-backup-name" placeholder="Backup-Name (z. B. Sicherung vor Event)" style="flex:1;min-width:200px;min-height:38px;border:1px solid var(--line);border-radius:9px;background:var(--input);color:var(--text);padding:0 11px">
                <button type="button" class="button sm" id="create-backup-btn">+ Backup erstellen</button>
              </div>
              <div id="server-backups-list"></div>
            </div>
            {% endif %}

            {% if group['id'] == 'team_updates' %}
            <div class="sub-helper-box">
              <div class="sub-helper-title">
                <span>Team-Update veröffentlichen (Beförderung / Rückstufung / Team-Info)</span>
              </div>
              <div style="display:grid;grid-template-columns:160px 1fr;gap:8px;margin-bottom:8px">
                <select id="tu-type" style="min-height:38px;border:1px solid var(--line);border-radius:9px;background:var(--input);color:var(--text);padding:0 10px">
                  <option value="Beförderung">Beförderung</option>
                  <option value="Rückstufung">Rückstufung</option>
                  <option value="Neuzugang">Neuzugang</option>
                  <option value="Team-Info">Team-Info</option>
                </select>
                <input type="text" id="tu-member" placeholder="@Teammitglied" style="min-height:38px;border:1px solid var(--line);border-radius:9px;background:var(--input);color:var(--text);padding:0 11px">
              </div>
              <div style="display:flex;gap:8px">
                <input type="text" id="tu-text" placeholder="Nachricht / Begründung..." style="flex:1;min-height:38px;border:1px solid var(--line);border-radius:9px;background:var(--input);color:var(--text);padding:0 11px">
                <button type="button" class="button sm" id="post-team-update-btn">Eintragen</button>
              </div>
              <div id="team-updates-list"></div>
            </div>
            {% endif %}

            {% if group['id'] == 'team_absences' %}
            <div class="sub-helper-box">
              <div class="sub-helper-title">
                <span>Team-Abwesenheit eintragen</span>
              </div>
              <div style="display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-bottom:8px">
                <input type="text" id="abs-member" placeholder="@Teammitglied" style="min-height:38px;border:1px solid var(--line);border-radius:9px;background:var(--input);color:var(--text);padding:0 11px">
                <input type="text" id="abs-until" placeholder="Bis wann? (z. B. 30.11.2026)" style="min-height:38px;border:1px solid var(--line);border-radius:9px;background:var(--input);color:var(--text);padding:0 11px">
              </div>
              <div style="display:flex;gap:8px">
                <input type="text" id="abs-reason" placeholder="Grund (Urlaub, Prüfungen, Privat)..." style="flex:1;min-height:38px;border:1px solid var(--line);border-radius:9px;background:var(--input);color:var(--text);padding:0 11px">
                <button type="button" class="button sm" id="add-absence-btn">+ Eintragen</button>
              </div>
              <div id="team-absences-list"></div>
            </div>
            {% endif %}

            {% if group['id'] == 'team_warns' %}
            <div class="sub-helper-box">
              <div class="sub-helper-title">
                <span>Team-Verwarnung / Strike dokumentieren</span>
              </div>
              <div style="display:grid;grid-template-columns:160px 1fr;gap:8px;margin-bottom:8px">
                <select id="tw-level" style="min-height:38px;border:1px solid var(--line);border-radius:9px;background:var(--input);color:var(--text);padding:0 10px">
                  <option value="Hinweis">Hinweis</option>
                  <option value="1. Verwarnung">1. Verwarnung</option>
                  <option value="2. Verwarnung">2. Verwarnung</option>
                  <option value="Strike">Strike</option>
                </select>
                <input type="text" id="tw-member" placeholder="@Teammitglied" style="min-height:38px;border:1px solid var(--line);border-radius:9px;background:var(--input);color:var(--text);padding:0 11px">
              </div>
              <div style="display:flex;gap:8px">
                <input type="text" id="tw-reason" placeholder="Grund / Vorfall..." style="flex:1;min-height:38px;border:1px solid var(--line);border-radius:9px;background:var(--input);color:var(--text);padding:0 11px">
                <button type="button" class="button sm" id="add-team-warn-btn">+ Speichern</button>
              </div>
              <div id="team-warns-list"></div>
            </div>
            {% endif %}

            <div class="fields">
              {% for f in group['fields'] %}
              {% set key = f[0] %}
              {% set label = f[1] %}
              {% set kind = f[2] %}
              <div class="field {% if kind == 'textarea' %}full{% endif %}">
                <label for="{{ key }}">{{ label }}</label>
                {% if kind == 'channel' %}
                  <div class="ch-picker" data-field="{{ key }}">
                    <input type="hidden" id="{{ key }}" name="{{ key }}" value="">
                    <button type="button" class="ch-trigger empty" aria-expanded="false">
                      <span class="ch-trigger-left">
                        <span class="ch-hash">#</span>
                        <span class="ch-name">Kanal auswählen…</span>
                      </span>
                      <span class="ch-cat-badge" hidden></span>
                      <span class="ch-arrow">▾</span>
                    </button>
                    <div class="ch-dropdown" hidden>
                      <div class="ch-search-box"><input type="search" class="ch-search" placeholder="Kanal suchen…"></div>
                      <div class="ch-list"></div>
                    </div>
                  </div>
                {% elif kind == 'role' %}
                  <div class="role-picker" data-field="{{ key }}">
                    <input type="hidden" id="{{ key }}" name="{{ key }}" value="">
                    <button type="button" class="role-trigger empty" aria-expanded="false">
                      <span class="role-trigger-left">
                        <span class="role-dot"></span>
                        <span class="role-name">Rolle auswählen…</span>
                      </span>
                      <span class="role-arrow">▾</span>
                    </button>
                    <div class="role-dropdown" hidden>
                      <div class="role-search-box"><input type="search" class="role-search" placeholder="Rolle suchen…"></div>
                      <div class="role-list"></div>
                    </div>
                  </div>
                {% elif kind == 'toggle' %}
                  <select id="{{ key }}" name="{{ key }}"><option value="0">Deaktiviert</option><option value="1">Aktiviert</option></select>
                {% elif kind == 'textarea' %}
                  <textarea id="{{ key }}" name="{{ key }}"></textarea>
                {% elif kind == 'number' %}
                  <input id="{{ key }}" name="{{ key }}" type="number">
                {% else %}
                  <input id="{{ key }}" name="{{ key }}" type="text">
                {% endif %}
              </div>
              {% endfor %}
            </div>

            <div class="embed-builder-wrap" data-embed-module="{{ group['id'] }}" data-module-title="{{ group['title'] }}">
              <div class="embed-builder-head">
                <div class="embed-builder-title">
                  <span class="role-svg-badge tile-gold" data-role-icon="code"></span>
                  <span>Discord Nachrichten &amp; Embed Editor</span>
                  <span class="embed-badge">Live Vorschau</span>
                </div>
                <div class="embed-actions-top">
                  <label class="embed-toggle-row">
                    <input type="checkbox" class="eb-enabled" checked>
                    <span>Als Embed senden</span>
                  </label>
                  <button type="button" class="button send-btn send-embed-btn">Embed schicken</button>
                </div>
              </div>

              <div class="embed-grid">
                <div class="embed-form-card">
                  <div class="embed-field">
                    <label>Nachricht über dem Embed (Content)</label>
                    <textarea class="eb-content" placeholder="z. B. Hey {user}, willkommen auf {server}!"></textarea>
                    <div class="var-chips" style="margin-top:6px">
                      <button type="button" class="var-chip" data-var="{user}">+ {user}</button>
                      <button type="button" class="var-chip" data-var="{server}">+ {server}</button>
                      <button type="button" class="var-chip" data-var="{memberCount}">+ {memberCount}</button>
                    </div>
                  </div>

                  <div class="embed-row-2">
                    <div class="embed-field">
                      <label>Embed Titel</label>
                      <input type="text" class="eb-title" placeholder="z. B. {{ group['title'] }} Info">
                    </div>
                    <div class="embed-field">
                      <label>Akzentfarbe</label>
                      <div class="color-input-wrap">
                        <input type="color" class="eb-color" value="#a1a1aa">
                        <span class="eb-color-hex">#A1A1AA</span>
                      </div>
                    </div>
                  </div>

                  <div class="embed-field">
                    <label>Embed Beschreibung</label>
                    <textarea class="eb-desc" placeholder="Beschreibe hier den Text, der in der Discord-Karte erscheint…"></textarea>
                  </div>

                  <div class="embed-row-2" style="grid-template-columns:1fr 1fr">
                    <div class="embed-field">
                      <label>Footer Text</label>
                      <input type="text" class="eb-footer" placeholder="Leer lassen für keinen Footer">
                    </div>
                    <div class="embed-field">
                      <label>Thumbnail / Bild URL (Optional)</label>
                      <input type="text" class="eb-image" placeholder="https://…">
                    </div>
                  </div>
                </div>

                <div class="dc-preview-box">
                  <div class="dc-preview-label">
                    <span>DISCORD VORSCHAU</span>
                    <span class="dc-preview-channel">#vorschau</span>
                  </div>
                  <div class="dc-msg">
                    <div class="dc-avatar"><span>N</span><img src="/media/bot-avatar.jpg" alt="NXRS Bot" onerror="this.remove()"></div>
                    <div class="dc-body">
                      <div class="dc-header">
                        <span class="dc-bot-name">NXRS</span>
                        <span class="dc-bot-tag">APP</span>
                        <span class="dc-time">Heute</span>
                      </div>
                      <div class="dc-content" hidden></div>
                      <div class="dc-embed">
                        <div class="dc-embed-inner">
                          <div class="dc-embed-author">
                            <span class="dc-embed-author-icon" data-embed-role-icon="{{ group['icon'] }}"></span>
                            <span class="dc-embed-author-text">{{ group['title'] }}</span>
                          </div>
                          <div class="dc-embed-title" hidden></div>
                          <div class="dc-embed-desc"></div>
                          <img class="dc-embed-image" alt="" hidden>
                          <div class="dc-embed-footer" hidden></div>
                        </div>
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </section>
          {% endfor %}

          <div class="save-row">
            <span id="save-message" role="status">Änderungen werden erst nach dem Speichern übernommen.</span>
            <button class="button" type="submit">Einstellungen speichern</button>
          </div>
        </form>
      </section>
    </div>
  </main>
</div>
<div class="toast" id="toast" role="status" aria-live="polite"></div>

<script>
const FIELD_GROUPS={{ field_groups_json|safe }};
const CURRENT_USER={{ (username if logged_in else "Gast")|tojson }};
const BOOL_KEYS={{ bool_fields_json|safe }};
const INT_KEYS={{ int_fields_json|safe }};
const DEFAULT_CHANNEL_FIELDS={{ channel_fields_json|safe }};
const DEFAULT_ROLE_FIELDS={{ role_fields_json|safe }};
const MODULE_PRIMARY_CHANNEL={{ primary_channels_json|safe }};

const TILE_COLOR_CLASSES={
  check:'tile-green',
  arrow_left:'tile-blue',
  flame:'tile-orange',
  shield:'tile-green',
  ban:'tile-red',
  lock:'tile-red',
  book:'tile-cyan',
  edit:'tile-green',
  gift:'tile-purple',
  dollar:'tile-green',
  trophy:'tile-gold',
  chat:'tile-pink',
  timer:'tile-pink',
  heart:'tile-red',
  twitch:'tile-purple',
  tiktok:'tile-pink',
  pin:'tile-red',
  search:'tile-red',
  info:'tile-blue',
  user:'tile-gold',
  target:'tile-red',
  star:'tile-gold',
  refresh:'tile-green',
  handshake:'tile-blue',
  palette:'tile-cyan',
  warning:'tile-gold',
  servers:'tile-blue',
  overview:'tile-gold',
  setup:'tile-cyan',
  hashtag:'tile-cyan',
  code:'tile-gold',
  cross:'tile-red',
};

const CUSTOM_ROLE_SVGS={
  check:'<svg viewBox="0 0 24 24"><path d="M20 6 9 17l-5-5"/></svg>',
  arrow_left:'<svg viewBox="0 0 24 24"><path d="M19 12H5"/><path d="m12 19-7-7 7-7"/></svg>',
  flame:'<svg viewBox="0 0 24 24"><path d="M8.5 14.5A2.5 2.5 0 0 0 11 12c0-1.38-.5-2-1-3-1.072-2.143-.224-4.054 2-6 .5 2.5 2 4.9 4 6.5 2 1.6 3 3.5 3 5.5a7 7 0 1 1-14 0c0-1.153.433-2.294 1-3a2.5 2.5 0 0 0 2.5 2.5z"/></svg>',
  shield:'<svg viewBox="0 0 24 24"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><path d="m9 12 2 2 4-4"/></svg>',
  ban:'<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="m6.5 17.5 11-11"/></svg>',
  lock:'<svg viewBox="0 0 24 24"><rect width="16" height="11" x="4" y="11" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/></svg>',
  book:'<svg viewBox="0 0 24 24"><path d="M2 3h6a4 4 0 0 1 4 4v14a3 3 0 0 0-3-3H2z"/><path d="M22 3h-6a4 4 0 0 0-4 4v14a3 3 0 0 1 3-3h7z"/></svg>',
  edit:'<svg viewBox="0 0 24 24"><path d="M17 3a2.85 2.83 0 1 1 4 4L7.5 20.5 2 22l1.5-5.5Z"/></svg>',
  gift:'<svg viewBox="0 0 24 24"><rect x="3" y="8" width="18" height="4" rx="1"/><path d="M12 8v13"/><path d="M19 12v7a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2v-7"/><path d="M7.5 8a2.5 2.5 0 0 1 0-5A4.8 8 0 0 1 12 8a4.8 8 0 0 1 4.5-5 2.5 2.5 0 0 1 0 5"/></svg>',
  dollar:'<svg viewBox="0 0 24 24"><path d="M12 2v20"/><path d="M17 5H9.5a3.5 3.5 0 0 0 0 7h5a3.5 3.5 0 0 1 0 7H6"/></svg>',
  trophy:'<svg viewBox="0 0 24 24"><path d="M6 9H4.5a2.5 2.5 0 0 1 0-5H6"/><path d="M18 9h1.5a2.5 2.5 0 0 0 0-5H18"/><path d="M4 22h16"/><path d="M10 14.66V17c0 .55-.47.98-.97 1.21C7.85 18.75 7 20.24 7 22"/><path d="M14 14.66V17c0 .55.47.98.97 1.21C16.15 18.75 17 20.24 17 22"/><path d="M18 2H6v7a6 6 0 0 0 12 0V2Z"/></svg>',
  chat:'<svg viewBox="0 0 24 24"><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/></svg>',
  timer:'<svg viewBox="0 0 24 24"><circle cx="12" cy="13" r="8"/><path d="M12 9v4l2 2"/><path d="M10 2h4"/></svg>',
  heart:'<svg viewBox="0 0 24 24"><path d="M19 14c1.49-1.46 3-3.21 3-5.5A5.5 5.5 0 0 0 16.5 3c-1.76 0-3 .5-4.5 2-1.5-1.5-2.74-2-4.5-2A5.5 5.5 0 0 0 2 8.5c0 2.3 1.5 4.05 3 5.5l7 7Z"/></svg>',
  twitch:'<svg viewBox="0 0 24 24"><path d="M21 2H3v16h5v4l4-4h5l4-4V2zm-10 9V7m5 4V7"/></svg>',
  tiktok:'<svg viewBox="0 0 24 24"><path d="M9 12a4 4 0 1 0 4 4V4a5 5 0 0 0 5 5"/></svg>',
  pin:'<svg viewBox="0 0 24 24"><path d="m15 4 5 5-1.5 1.5-1.5-.5-4 4 .5 1.5-1.5 1.5-5-5 1.5-1.5 1.5.5 4-4-.5-1.5Z"/><path d="m7 17-4 4"/></svg>',
  search:'<svg viewBox="0 0 24 24"><circle cx="11" cy="11" r="7"/><path d="m21 21-4.35-4.35"/></svg>',
  info:'<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="M12 8h.01"/><path d="M11 12h1v4h1"/></svg>',
  user:'<svg viewBox="0 0 24 24"><circle cx="12" cy="8" r="4"/><path d="M20 21a8 8 0 0 0-16 0"/></svg>',
  target:'<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="4"/><path d="M12 1v3"/><path d="M12 20v3"/><path d="M1 12h3"/><path d="M20 12h3"/></svg>',
  star:'<svg viewBox="0 0 24 24"><polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"/></svg>',
  refresh:'<svg viewBox="0 0 24 24"><path d="M21 12a9 9 0 0 0-9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/><path d="M3 3v5h5"/><path d="M3 12a9 9 0 0 0 9 9 9.75 9.75 0 0 0 6.74-2.74L21 16"/><path d="M16 16h5v5"/></svg>',
  handshake:'<svg viewBox="0 0 24 24"><path d="m11 17 2 2a1 1 0 1 0 3-3"/><path d="m14 14 2.5 2.5a1 1 0 1 0 3-3l-3.88-3.88a3 3 0 0 0-4.24 0l-.88.88a1 1 0 1 1-3-3l2.81-2.81a5.79 5.79 0 0 1 7.06-.87l.47.28a2 2 0 0 0 1.42.25L21 4"/><path d="m21 3 1 11h-2"/><path d="M3 3 2 14l6.5 6.5a1 1 0 1 0 3-3"/><path d="M3 4h8"/></svg>',
  palette:'<svg viewBox="0 0 24 24"><circle cx="13.5" cy="6.5" r=".5" fill="currentColor"/><circle cx="17.5" cy="10.5" r=".5" fill="currentColor"/><circle cx="8.5" cy="7.5" r=".5" fill="currentColor"/><circle cx="6.5" cy="12.5" r=".5" fill="currentColor"/><path d="M12 2C6.5 2 2 6.5 2 12s4.5 10 10 10c.926 0 1.648-.746 1.648-1.688 0-.437-.18-.835-.437-1.125-.29-.289-.438-.652-.438-1.125a1.64 1.64 0 0 1 1.668-1.668h1.996c3.051 0 5.555-2.503 5.555-5.554C21.965 6.012 17.461 2 12 2z"/></svg>',
  warning:'<svg viewBox="0 0 24 24"><path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3Z"/><path d="M12 9v4"/><path d="M12 17h.01"/></svg>',
  servers:'<svg viewBox="0 0 24 24"><rect width="18" height="7" x="3" y="3" rx="2"/><rect width="18" height="7" x="3" y="14" rx="2"/></svg>',
  overview:'<svg viewBox="0 0 24 24"><rect width="7" height="9" x="3" y="3" rx="1"/><rect width="7" height="5" x="14" y="3" rx="1"/><rect width="7" height="9" x="14" y="12" rx="1"/><rect width="7" height="5" x="3" y="16" rx="1"/></svg>',
  setup:'<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/></svg>',
  hashtag:'<svg viewBox="0 0 24 24"><line x1="4" x2="20" y1="9" y2="9"/><line x1="4" x2="20" y1="15" y2="15"/><line x1="10" x2="8" y1="3" y2="21"/><line x1="16" x2="14" y1="3" y2="21"/></svg>',
  code:'<svg viewBox="0 0 24 24"><polyline points="16 18 22 12 16 6"/><polyline points="8 6 2 12 8 18"/></svg>',
  cross:'<svg viewBox="0 0 24 24"><path d="M18 6 6 18"/><path d="m6 6 12 12"/></svg>',
};

function applyTileStyle(el,iconKey){
  if(!el)return;
  Object.values(TILE_COLOR_CLASSES).forEach(cls=>el.classList.remove(cls));
  if(TILE_COLOR_CLASSES[iconKey])el.classList.add(TILE_COLOR_CLASSES[iconKey]);
  if(CUSTOM_ROLE_SVGS[iconKey])el.innerHTML=CUSTOM_ROLE_SVGS[iconKey];
}

function renderStaticRoleIcons(){
  document.querySelectorAll('[data-role-icon], [data-embed-role-icon]').forEach(el=>{
    const key=el.dataset.roleIcon || el.dataset.embedRoleIcon;
    applyTileStyle(el,key);
  });
}
renderStaticRoleIcons();

const toastEl=document.getElementById('toast');
let toastTimer,guilds=[],guildChannels=[],guildRoles=[],selectedGuild=null,currentSettings={},activeSubView='servers',activeModuleId=null,dashboardMode='server',syncInFlight=false,lastSyncTime=null;
let latestOverviewData={members:0,channels:0,roles:0,categories:0,joins_7d:0,leaves_7d:0,join_pct:'0.0%',leave_pct:'0.0%',bot_in_guild:false};

function toast(msg){toastEl.textContent=msg;toastEl.classList.add('show');clearTimeout(toastTimer);toastTimer=setTimeout(()=>toastEl.classList.remove('show'),3200)}
function statusPill(textId,dotId,text,state='ok'){document.getElementById(textId).textContent=text;document.getElementById(dotId).className='pill-dot'+(state==='ok'?'':` ${state}`)}
async function api(url,options={}){
  const merged={cache:'no-store',...options};
  const r=await fetch(url,merged);
  let d={};try{d=await r.json()}catch{}
  if(!r.ok)throw Error(d.error||d.message||`HTTP ${r.status}`);
  return d;
}

if(localStorage.getItem('nxrs_agb_accepted')!=='true'){
  document.getElementById('agb-modal').hidden=false;
}
document.getElementById('agb-confirm-btn').addEventListener('click',()=>{
  if(!document.getElementById('agb-accept-check').checked){
    toast('Bitte akzeptiere zuerst die AGB & Datenschutzrichtlinien.');
    return;
  }
  localStorage.setItem('nxrs_agb_accepted','true');
  document.getElementById('agb-modal').hidden=true;
  toast('AGB & Datenschutz akzeptiert.');
});
document.getElementById('sidebar-agb-btn').addEventListener('click',()=>{
  document.getElementById('agb-modal').hidden=false;
});

function updatePremiumBadge(){
  const chip=document.getElementById('sidebar-plan-chip');
  const isPrem=Number(currentSettings.is_premium||0)===1;
  chip.textContent=isPrem?'NXRS PRO':'FREE';
  chip.classList.toggle('premium',isPrem);
}
document.getElementById('open-premium-btn').addEventListener('click',()=>{
  if(!selectedGuild){toast('Bitte wähle zuerst einen Server aus.');return}
  document.getElementById('premium-key-input').value=currentSettings.premium_key||'';
  document.getElementById('premium-modal').hidden=false;
});
document.getElementById('close-premium-btn').addEventListener('click',()=>{
  document.getElementById('premium-modal').hidden=true;
});
document.getElementById('redeem-premium-btn').addEventListener('click',async()=>{
  const key=document.getElementById('premium-key-input').value.trim();
  if(key.length<6){toast('Bitte gültigen NXRS-PRO-Key eingeben.');return}
  currentSettings.is_premium=1;
  currentSettings.premium_key=key;
  await persistCurrentSettings('NXRS-PRO-Key aktiviert!');
  document.getElementById('premium-modal').hidden=true;
});
document.getElementById('toggle-premium-direct-btn').addEventListener('click',async()=>{
  currentSettings.is_premium=Number(currentSettings.is_premium||0)===1?0:1;
  await persistCurrentSettings(currentSettings.is_premium?'NXRS PRO aktiviert!':'Auf Free-Plan gewechselt.');
});

document.querySelectorAll('.mode-switch-btn').forEach(btn=>{
  btn.addEventListener('click',()=>{
    dashboardMode=btn.dataset.dashMode;
    document.querySelectorAll('.mode-switch-btn').forEach(b=>b.classList.toggle('active',b===btn));
    if(dashboardMode==='team'){
      switchSubView('module','team_list');
    }else{
      switchSubView('overview');
    }
  });
});

function renderTicketPanelsList(){
  const box=document.getElementById('ticket-panels-list');
  if(!box)return;
  let panels=[];
  try{panels=JSON.parse(currentSettings.ticket_panels_json||'[]')}catch{}
  box.replaceChildren();
  panels.forEach((p,idx)=>{
    const row=document.createElement('div');
    row.className='item-row';
    row.innerHTML=`<span><strong>${p.name}</strong> → <code>${p.channel}</code></span><button type="button" class="button danger sm">Entfernen</button>`;
    row.querySelector('button').addEventListener('click',()=>{
      panels.splice(idx,1);
      currentSettings.ticket_panels_json=JSON.stringify(panels);
      renderTicketPanelsList();
    });
    box.append(row);
  });
}
const addTicketPanelBtn=document.getElementById('add-ticket-panel-btn');
if(addTicketPanelBtn){
  addTicketPanelBtn.addEventListener('click',()=>{
    const name=document.getElementById('ticket-panel-name-inp').value.trim();
    const ch=document.getElementById('ticket-panel-ch-inp').value.trim();
    if(!name||!ch){toast('Bitte Panel-Name und Channel angeben.');return}
    let panels=[];
    try{panels=JSON.parse(currentSettings.ticket_panels_json||'[]')}catch{}
    panels.push({name,channel:ch});
    currentSettings.ticket_panels_json=JSON.stringify(panels);
    document.getElementById('ticket-panel-name-inp').value='';
    document.getElementById('ticket-panel-ch-inp').value='';
    renderTicketPanelsList();
    toast('Ticket-Panel hinzugefügt (Speichern nicht vergessen).');
  });
}
document.querySelectorAll('#ticket-placeholder-chips .ph-chip').forEach(chip=>{
  chip.addEventListener('click',()=>{
    const inp=document.getElementById('ticket_channel_pattern');
    if(inp){inp.value+=(inp.value&&!inp.value.endsWith('-')?'-':'')+chip.dataset.ph;inp.focus()}
  });
});

const createBdayBtn=document.getElementById('create-bday-role-btn');
if(createBdayBtn){
  createBdayBtn.addEventListener('click',async()=>{
    if(!selectedGuild)return;
    const roleName=document.getElementById('birthday_role_name').value.trim()||'Geburtstagskind';
    createBdayBtn.disabled=true;
    try{
      const res=await api(`/api/guilds/${encodeURIComponent(selectedGuild.id)}/create-birthday-role`,{
        method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({name:roleName})
      });
      await refreshChannelsAndRoles(selectedGuild.id,true);
      if(res.role&&res.role.id){
        const picker=document.querySelector('.role-picker[data-field="birthday_role_id"]');
        if(picker)setRolePickerValue(picker,res.role.id);
      }
      toast(`Geburtstagsrolle „${roleName}“ auf dem Server erstellt!`);
    }catch(e){
      toast(e.message);
    }finally{
      createBdayBtn.disabled=false;
    }
  });
}

function channelTypeBadge(type){
  if(type===4)return '📁';
  if(type===2)return '🔊';
  return '#';
}

function escapeHtml(value){
  return String(value ?? '')
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#39;');
}

function isUserTyping(){
  const el=document.activeElement;
  if(!el)return false;
  const tag=el.tagName;
  return tag==='INPUT'||tag==='TEXTAREA'||el.isContentEditable;
}

async function loadServerBackups(){
  if(!selectedGuild)return;
  const listEl=document.getElementById('server-backups-list');
  const badgeEl=document.getElementById('backup-limit-badge');
  if(!listEl)return;
  try{
    const data=await api(`/api/guilds/${encodeURIComponent(selectedGuild.id)}/backups`);
    const items=data.backups||[];
    const maxB=data.max_backups||1;
    badgeEl.textContent=`${items.length} / ${maxB} ${maxB===10?'NXRS PRO':'Free'}`;
    listEl.replaceChildren();
    if(!items.length){
      listEl.innerHTML='<p style="margin:8px 0 0;font-size:12px;color:var(--muted)">Noch kein Backup gespeichert.</p>';
      return;
    }
    for(const b of items){
      const dt=new Date(b.created_at*1000).toLocaleString('de-DE');
      const chList=Array.isArray(b.channels)?b.channels:[];
      const chPreview=chList.length
        ? chList.map(c=>`<span class="backup-ch-pill">${channelTypeBadge(c.type)} ${escapeHtml(c.name)}</span>`).join('')
        : '<span style="color:var(--muted);font-size:11px">Keine Kanäle im Snapshot (Bot-Token / Server-Zugriff prüfen)</span>';

      const row=document.createElement('div');
      row.className='item-row';
      row.style.alignItems='flex-start';
      row.innerHTML=`
        <div style="flex:1;min-width:0">
          <strong>${escapeHtml(b.name)}</strong> <span style="color:var(--muted);font-size:11px">(${escapeHtml(dt)})</span><br>
          <span style="color:#ffffff;font-size:11.5px">${escapeHtml(b.summary)}</span>
          <div style="margin-top:6px;max-height:96px;overflow-y:auto">${chPreview}</div>
        </div>
        <div style="display:flex;gap:6px;flex-shrink:0">
          <button type="button" class="button secondary sm restore-bkp">Wiederherstellen</button>
          <button type="button" class="button danger sm del-bkp">Löschen</button>
        </div>
      `;
      row.querySelector('.restore-bkp').addEventListener('click',async()=>{
        try{
          const r=await api(`/api/guilds/${encodeURIComponent(selectedGuild.id)}/backups/${b.id}/restore`,{method:'POST'});
          await refreshChannelsAndRoles(selectedGuild.id,true);
          toast(r.message||'Wiederherstellung gestartet.');
        }catch(e){toast(e.message)}
      });
      row.querySelector('.del-bkp').addEventListener('click',async()=>{
        try{
          await api(`/api/guilds/${encodeURIComponent(selectedGuild.id)}/backups/${b.id}`,{method:'DELETE'});
          loadServerBackups();
          toast('Backup gelöscht.');
        }catch(e){toast(e.message)}
      });
      listEl.append(row);
    }
  }catch(e){
    listEl.textContent='Fehler beim Laden der Backups: '+e.message;
  }
}
const createBkpBtn=document.getElementById('create-backup-btn');
if(createBkpBtn){
  createBkpBtn.addEventListener('click',async()=>{
    if(!selectedGuild)return;
    const name=document.getElementById('new-backup-name').value.trim()||'NXRS Backup';
    createBkpBtn.disabled=true;
    try{
      await api(`/api/guilds/${encodeURIComponent(selectedGuild.id)}/backups`,{
        method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({name})
      });
      document.getElementById('new-backup-name').value='';
      await Promise.all([loadServerBackups(),refreshChannelsAndRoles(selectedGuild.id,true)]);
      toast('Backup & Kanäle erfolgreich synchronisiert!');
    }catch(e){
      toast(e.message);
    }finally{
      createBkpBtn.disabled=false;
    }
  });
}

function renderTeamUpdatesList(){
  const box=document.getElementById('team-updates-list');
  if(!box)return;
  let updates=[];
  try{updates=JSON.parse(currentSettings.team_updates_json||'[]')}catch{}
  box.replaceChildren();
  updates.forEach((u,idx)=>{
    const row=document.createElement('div');
    row.className='item-row';
    row.innerHTML=`<span><span class="embed-badge">${u.type}</span> <strong>${u.member}</strong>: ${u.text}</span><button type="button" class="button danger sm">✕</button>`;
    row.querySelector('button').addEventListener('click',()=>{
      updates.splice(idx,1);
      currentSettings.team_updates_json=JSON.stringify(updates);
      const ta=document.getElementById('team_updates_json');
      if(ta)ta.value=currentSettings.team_updates_json;
      renderTeamUpdatesList();
    });
    box.append(row);
  });
}
const postTuBtn=document.getElementById('post-team-update-btn');
if(postTuBtn){
  postTuBtn.addEventListener('click',async()=>{
    const type=document.getElementById('tu-type').value;
    const member=document.getElementById('tu-member').value.trim()||'@Team';
    const text=document.getElementById('tu-text').value.trim();
    if(!text){toast('Bitte Nachricht für das Team-Update eingeben.');return}
    let updates=[];
    try{updates=JSON.parse(currentSettings.team_updates_json||'[]')}catch{}
    updates.unshift({type,member,text,date:new Date().toLocaleDateString('de-DE')});
    currentSettings.team_updates_json=JSON.stringify(updates);
    const ta=document.getElementById('team_updates_json');
    if(ta)ta.value=currentSettings.team_updates_json;
    document.getElementById('tu-member').value='';
    document.getElementById('tu-text').value='';
    renderTeamUpdatesList();
    await persistCurrentSettings('Team-Update gespeichert!');
  });
}

function renderTeamAbsencesList(){
  const box=document.getElementById('team-absences-list');
  if(!box)return;
  let items=[];
  try{items=JSON.parse(currentSettings.absences_json||'[]')}catch{}
  box.replaceChildren();
  items.forEach((a,idx)=>{
    const row=document.createElement('div');
    row.className='item-row';
    row.innerHTML=`<span><strong>${a.member}</strong> (bis ${a.until}): ${a.reason}</span><button type="button" class="button danger sm">✕</button>`;
    row.querySelector('button').addEventListener('click',()=>{
      items.splice(idx,1);
      currentSettings.absences_json=JSON.stringify(items);
      const ta=document.getElementById('absences_json');
      if(ta)ta.value=currentSettings.absences_json;
      renderTeamAbsencesList();
    });
    box.append(row);
  });
}
const addAbsBtn=document.getElementById('add-absence-btn');
if(addAbsBtn){
  addAbsBtn.addEventListener('click',async()=>{
    const member=document.getElementById('abs-member').value.trim()||'@Team';
    const until=document.getElementById('abs-until').value.trim()||'Offen';
    const reason=document.getElementById('abs-reason').value.trim();
    if(!reason){toast('Bitte einen Grund für die Abwesenheit angeben.');return}
    let items=[];
    try{items=JSON.parse(currentSettings.absences_json||'[]')}catch{}
    items.unshift({member,until,reason});
    currentSettings.absences_json=JSON.stringify(items);
    const ta=document.getElementById('absences_json');
    if(ta)ta.value=currentSettings.absences_json;
    document.getElementById('abs-member').value='';
    document.getElementById('abs-until').value='';
    document.getElementById('abs-reason').value='';
    renderTeamAbsencesList();
    await persistCurrentSettings('Abwesenheit gespeichert!');
  });
}

function renderTeamWarnsList(){
  const box=document.getElementById('team-warns-list');
  if(!box)return;
  let items=[];
  try{items=JSON.parse(currentSettings.team_warns_json||'[]')}catch{}
  box.replaceChildren();
  items.forEach((w,idx)=>{
    const row=document.createElement('div');
    row.className='item-row';
    row.innerHTML=`<span><span class="embed-badge">${w.level}</span> <strong>${w.member}</strong>: ${w.reason}</span><button type="button" class="button danger sm">✕</button>`;
    row.querySelector('button').addEventListener('click',()=>{
      items.splice(idx,1);
      currentSettings.team_warns_json=JSON.stringify(items);
      const ta=document.getElementById('team_warns_json');
      if(ta)ta.value=currentSettings.team_warns_json;
      renderTeamWarnsList();
    });
    box.append(row);
  });
}
const addTwBtn=document.getElementById('add-team-warn-btn');
if(addTwBtn){
  addTwBtn.addEventListener('click',async()=>{
    const level=document.getElementById('tw-level').value;
    const member=document.getElementById('tw-member').value.trim()||'@Team';
    const reason=document.getElementById('tw-reason').value.trim();
    if(!reason){toast('Bitte einen Grund angeben.');return}
    let items=[];
    try{items=JSON.parse(currentSettings.team_warns_json||'[]')}catch{}
    items.unshift({level,member,reason,date:new Date().toLocaleDateString('de-DE')});
    currentSettings.team_warns_json=JSON.stringify(items);
    const ta=document.getElementById('team_warns_json');
    if(ta)ta.value=currentSettings.team_warns_json;
    document.getElementById('tw-member').value='';
    document.getElementById('tw-reason').value='';
    renderTeamWarnsList();
    await persistCurrentSettings('Team-Eintrag gespeichert!');
  });
}

function iconUrl(g){return g.icon?`https://cdn.discordapp.com/icons/${g.id}/${g.icon}.png?size=128`:null}
function avatarNode(g){
  const src=iconUrl(g);
  if(src){
    const img=document.createElement('img');img.src=src;img.alt='';
    img.onerror=()=>{const f=document.createElement('div');f.className='guild-avatar';f.textContent=(g.name||'?').slice(0,2).toUpperCase();img.replaceWith(f)};
    return img;
  }
  const f=document.createElement('div');f.className='guild-avatar';f.textContent=(g.name||'?').slice(0,2).toUpperCase();return f;
}

function closeServerMenu(){document.getElementById('server-control').classList.remove('open');document.getElementById('server-menu').hidden=true;document.getElementById('server-toggle').setAttribute('aria-expanded','false')}
function openServerMenu(){const m=document.getElementById('server-menu');m.hidden=!m.hidden;document.getElementById('server-control').classList.toggle('open',!m.hidden);document.getElementById('server-toggle').setAttribute('aria-expanded',String(!m.hidden))}

function closePickers(except=null){
  document.querySelectorAll('.ch-picker, .role-picker').forEach(p=>{
    if(p===except)return;
    p.querySelector('.ch-dropdown, .role-dropdown').hidden=true;
    const trig=p.querySelector('.ch-trigger, .role-trigger');
    trig.classList.remove('open');
    trig.setAttribute('aria-expanded','false');
  });
}

function getTargetChannelIdForModule(moduleId){
  const modSec=document.querySelector(`.module-fields[data-module="${moduleId}"]`);
  if(!modSec)return '';
  const primaryField=MODULE_PRIMARY_CHANNEL[moduleId];
  if(primaryField){
    const inp=modSec.querySelector(`input[name="${primaryField}"]`);
    if(inp && inp.value)return inp.value;
  }
  const anyCh=modSec.querySelector('.ch-picker input[type="hidden"]');
  return anyCh && anyCh.value ? anyCh.value : '';
}

function setChannelPickerValue(picker,channelId){
  const input=picker.querySelector('input[type="hidden"]');
  const trigger=picker.querySelector('.ch-trigger');
  const nameEl=picker.querySelector('.ch-name');
  const badgeEl=picker.querySelector('.ch-cat-badge');
  input.value=channelId||'';

  const found=guildChannels.find(c=>String(c.id)===String(channelId));
  if(found){
    trigger.classList.remove('empty');
    nameEl.textContent=found.name;
    if(found.category){badgeEl.textContent=found.category;badgeEl.hidden=false}else{badgeEl.hidden=true}
  }else if(channelId){
    trigger.classList.remove('empty');
    nameEl.textContent=`Kanal (${channelId})`;
    badgeEl.hidden=true;
  }else{
    trigger.classList.add('empty');
    nameEl.textContent='Kanal auswählen…';
    badgeEl.hidden=true;
  }
  updatePreviewChannelName();
}

function refreshOpenPickers(){
  document.querySelectorAll('.ch-picker').forEach(picker=>{
    setChannelPickerValue(picker,picker.querySelector('input[type="hidden"]').value||'');
    const dd=picker.querySelector('.ch-dropdown');
    if(dd && !dd.hidden)renderChannelDropdownList(picker,picker.querySelector('.ch-search').value||'');
  });
  document.querySelectorAll('.role-picker').forEach(picker=>{
    setRolePickerValue(picker,picker.querySelector('input[type="hidden"]').value||'');
    const dd=picker.querySelector('.role-dropdown');
    if(dd && !dd.hidden)renderRoleDropdownList(picker,picker.querySelector('.role-search').value||'');
  });
}

function renderChannelDropdownList(picker,query=''){
  const list=picker.querySelector('.ch-list');
  const currentVal=picker.querySelector('input[type="hidden"]').value;
  list.replaceChildren();

  const clearBtn=document.createElement('button');
  clearBtn.type='button';
  clearBtn.className='ch-option ch-clear';
  clearBtn.innerHTML='<span class="ch-option-left"><span class="ch-option-hash">✕</span><span>Kein Kanal festgelegt</span></span>';
  clearBtn.addEventListener('click',()=>{setChannelPickerValue(picker,'');closePickers()});
  list.append(clearBtn);

  const q=query.trim().toLowerCase();
  const filtered=guildChannels.filter(c=>!q || c.name.toLowerCase().includes(q) || (c.category||'').toLowerCase().includes(q));
  if(!filtered.length){
    const empty=document.createElement('div');
    empty.style.cssText='padding:12px;text-align:center;color:var(--muted);font-size:12px';
    empty.textContent=guildChannels.length?'Kein passender Kanal gefunden.':'Keine Kanäle geladen.';
    list.append(empty);
    return;
  }

  let lastCat=null;
  for(const c of filtered){
    const cat=c.category||'KANÄLE';
    if(cat!==lastCat){
      lastCat=cat;
      const lbl=document.createElement('div');
      lbl.className='ch-group-label';
      lbl.textContent=cat;
      list.append(lbl);
    }
    const opt=document.createElement('button');
    opt.type='button';
    const isSel=String(c.id)===String(currentVal);
    opt.className='ch-option'+(isSel?' selected':'');
    opt.innerHTML=`<span class="ch-option-left"><span class="ch-option-hash">#</span><span>${c.name}</span></span>${isSel?'<span class="ch-check">✓</span>':''}`;
    opt.addEventListener('click',()=>{
      setChannelPickerValue(picker,c.id);
      renderChannelDropdownList(picker,picker.querySelector('.ch-search').value);
      closePickers();
    });
    list.append(opt);
  }
}

function setRolePickerValue(picker,roleId){
  const input=picker.querySelector('input[type="hidden"]');
  const trigger=picker.querySelector('.role-trigger');
  const nameEl=picker.querySelector('.role-name');
  const dotEl=picker.querySelector('.role-dot');
  input.value=roleId||'';

  const found=guildRoles.find(r=>String(r.id)===String(roleId));
  if(found){
    trigger.classList.remove('empty');
    nameEl.textContent=found.name;
    dotEl.style.background=found.color||'#a1a1aa';
  }else if(roleId){
    trigger.classList.remove('empty');
    nameEl.textContent=`Rolle (${roleId})`;
    dotEl.style.background='#a1a1aa';
  }else{
    trigger.classList.add('empty');
    nameEl.textContent='Rolle auswählen…';
    dotEl.style.background='';
  }
}

function renderRoleDropdownList(picker,query=''){
  const list=picker.querySelector('.role-list');
  const currentVal=picker.querySelector('input[type="hidden"]').value;
  list.replaceChildren();

  const clearBtn=document.createElement('button');
  clearBtn.type='button';
  clearBtn.className='role-option ch-clear';
  clearBtn.innerHTML='<span class="role-option-left"><span class="role-option-hash">✕</span><span>Keine Rolle festgelegt</span></span>';
  clearBtn.addEventListener('click',()=>{setRolePickerValue(picker,'');closePickers()});
  list.append(clearBtn);

  const q=query.trim().toLowerCase();
  const filtered=guildRoles.filter(r=>!q || r.name.toLowerCase().includes(q));
  if(!filtered.length){
    const empty=document.createElement('div');
    empty.style.cssText='padding:12px;text-align:center;color:var(--muted);font-size:12px';
    empty.textContent=guildRoles.length?'Keine passende Rolle gefunden.':'Keine Serverrollen geladen.';
    list.append(empty);
    return;
  }

  for(const r of filtered){
    const opt=document.createElement('button');
    opt.type='button';
    const isSel=String(r.id)===String(currentVal);
    opt.className='role-option'+(isSel?' selected':'');
    opt.innerHTML=`<span class="role-option-left"><span class="role-dot" style="background:${r.color}"></span><span>${r.name}</span></span>${isSel?'<span class="ch-check">✓</span>':''}`;
    opt.addEventListener('click',()=>{
      setRolePickerValue(picker,r.id);
      renderRoleDropdownList(picker,picker.querySelector('.role-search').value);
      closePickers();
    });
    list.append(opt);
  }
}

document.querySelectorAll('.ch-picker').forEach(picker=>{
  const trigger=picker.querySelector('.ch-trigger');
  const dropdown=picker.querySelector('.ch-dropdown');
  const search=picker.querySelector('.ch-search');
  trigger.addEventListener('click',e=>{
    e.stopPropagation();
    const opening=dropdown.hidden;
    closePickers(picker);
    dropdown.hidden=!opening;
    trigger.classList.toggle('open',opening);
    trigger.setAttribute('aria-expanded',String(opening));
    if(opening){search.value='';renderChannelDropdownList(picker,'');setTimeout(()=>search.focus(),20)}
  });
  search.addEventListener('input',()=>renderChannelDropdownList(picker,search.value));
  dropdown.addEventListener('click',e=>e.stopPropagation());
});

document.querySelectorAll('.role-picker').forEach(picker=>{
  const trigger=picker.querySelector('.role-trigger');
  const dropdown=picker.querySelector('.role-dropdown');
  const search=picker.querySelector('.role-search');
  trigger.addEventListener('click',e=>{
    e.stopPropagation();
    const opening=dropdown.hidden;
    closePickers(picker);
    dropdown.hidden=!opening;
    trigger.classList.toggle('open',opening);
    trigger.setAttribute('aria-expanded',String(opening));
    if(opening){search.value='';renderRoleDropdownList(picker,'');setTimeout(()=>search.focus(),20)}
  });
  search.addEventListener('input',()=>renderRoleDropdownList(picker,search.value));
  dropdown.addEventListener('click',e=>e.stopPropagation());
});

document.addEventListener('click',e=>{
  if(!document.getElementById('server-control').contains(e.target))closeServerMenu();
  closePickers();
});

function formatDiscordVars(text){
  const srv=selectedGuild?selectedGuild.name:'Dein Server';
  const usr=CURRENT_USER;
  return (text||'')
    .replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;')
    .replace(/\{user\}|%USER%/gi,`<span class="dc-mention">@${usr}</span>`)
    .replace(/\{server\}|%SERVER%/gi,`<strong>${srv}</strong>`)
    .replace(/\{memberCount\}/gi,String(latestOverviewData.members||'—'));
}

function updatePreviewChannelName(){
  if(!activeModuleId)return;
  const modSec=document.querySelector(`.module-fields[data-module="${activeModuleId}"]`);
  if(!modSec)return;
  const label=modSec.querySelector('.dc-preview-channel');
  if(!label)return;
  const targetId=getTargetChannelIdForModule(activeModuleId);
  const found=targetId?guildChannels.find(c=>String(c.id)===String(targetId)):null;
  label.textContent=found?`#${found.name}`:'#vorschau';
}

function syncEmbedPreview(wrap){
  const enabled=wrap.querySelector('.eb-enabled').checked;
  const content=wrap.querySelector('.eb-content').value;
  const title=wrap.querySelector('.eb-title').value;
  const color=wrap.querySelector('.eb-color').value||'#a1a1aa';
  const desc=wrap.querySelector('.eb-desc').value;
  const footer=wrap.querySelector('.eb-footer').value;
  const image=wrap.querySelector('.eb-image').value.trim();

  wrap.querySelector('.eb-color-hex').textContent=color.toUpperCase();
  const contentEl=wrap.querySelector('.dc-content');
  if(content.trim()){contentEl.hidden=false;contentEl.innerHTML=formatDiscordVars(content)}else{contentEl.hidden=true}

  const embedBox=wrap.querySelector('.dc-embed');
  embedBox.hidden=!enabled;
  embedBox.style.borderColor=color;

  const modId=wrap.dataset.embedModule;
  const group=FIELD_GROUPS.find(g=>g.id===modId);
  const defaultDesc=group?group.description:'Hier erscheint deine konfigurierte Nachricht auf Discord.';

  const titleEl=wrap.querySelector('.dc-embed-title');
  if(title.trim()){titleEl.hidden=false;titleEl.innerHTML=formatDiscordVars(title.trim())}else{titleEl.hidden=true}

  wrap.querySelector('.dc-embed-desc').innerHTML=formatDiscordVars(desc.trim()||defaultDesc);

  const footerEl=wrap.querySelector('.dc-embed-footer');
  if(footer.trim()){footerEl.hidden=false;footerEl.textContent=footer.trim()}else{footerEl.hidden=true;footerEl.textContent=''}

  const imgEl=wrap.querySelector('.dc-embed-image');
  if(image && (image.startsWith('http://')||image.startsWith('https://'))){
    imgEl.src=image;imgEl.hidden=false;imgEl.onerror=()=>{imgEl.hidden=true};
  }else{imgEl.hidden=true}
}

document.querySelectorAll('.embed-builder-wrap').forEach(wrap=>{
  wrap.querySelectorAll('input,textarea').forEach(inp=>{
    inp.addEventListener('input',()=>syncEmbedPreview(wrap));
    inp.addEventListener('change',()=>syncEmbedPreview(wrap));
  });
  wrap.querySelectorAll('.var-chip').forEach(chip=>{
    chip.addEventListener('click',()=>{
      const target=wrap.querySelector('.eb-desc')||wrap.querySelector('.eb-content');
      target.value+=(target.value&&!target.value.endsWith(' ')?' ':'')+chip.dataset.var;
      syncEmbedPreview(wrap);
      target.focus();
    });
  });

  const sendBtn=wrap.querySelector('.send-embed-btn');
  if(sendBtn){
    sendBtn.addEventListener('click',async()=>{
      if(!selectedGuild)return;
      const modId=wrap.dataset.embedModule;
      const targetCh=getTargetChannelIdForModule(modId);
      if(!targetCh){toast('Bitte zuerst oben im Modul einen Kanal auswählen.');return}
      sendBtn.disabled=true;
      const oldTxt=sendBtn.textContent;
      sendBtn.textContent='Wird gesendet…';
      try{
        await api(`/api/guilds/${encodeURIComponent(selectedGuild.id)}/send-embed`,{
          method:'POST',
          headers:{'Content-Type':'application/json'},
          body:JSON.stringify({
            channel_id:targetCh,
            module_id:modId,
            module_title:wrap.dataset.moduleTitle||modId,
            enabled:wrap.querySelector('.eb-enabled').checked?1:0,
            content:wrap.querySelector('.eb-content').value,
            title:wrap.querySelector('.eb-title').value,
            color:wrap.querySelector('.eb-color').value,
            description:wrap.querySelector('.eb-desc').value,
            footer:wrap.querySelector('.eb-footer').value,
            image:wrap.querySelector('.eb-image').value,
          }),
        });
        toast('Embed direkt auf Discord geschickt.');
      }catch(err){
        toast('Senden fehlgeschlagen: '+err.message);
      }finally{
        sendBtn.disabled=false;
        sendBtn.textContent=oldTxt;
      }
    });
  }
  syncEmbedPreview(wrap);
});

function collectModuleEmbeds(){
  const out={};
  document.querySelectorAll('.embed-builder-wrap').forEach(wrap=>{
    const id=wrap.dataset.embedModule;
    out[id]={
      enabled:wrap.querySelector('.eb-enabled').checked?1:0,
      content:wrap.querySelector('.eb-content').value,
      title:wrap.querySelector('.eb-title').value,
      color:wrap.querySelector('.eb-color').value,
      description:wrap.querySelector('.eb-desc').value,
      footer:wrap.querySelector('.eb-footer').value,
      image:wrap.querySelector('.eb-image').value,
    };
  });
  return out;
}

function applyModuleEmbeds(raw){
  let parsed={};
  try{parsed=typeof raw==='string'?JSON.parse(raw||'{}'):(raw||{})}catch{}
  document.querySelectorAll('.embed-builder-wrap').forEach(wrap=>{
    const id=wrap.dataset.embedModule;
    const d=parsed[id]||{};
    wrap.querySelector('.eb-enabled').checked=d.enabled!==undefined?Boolean(Number(d.enabled)):true;
    wrap.querySelector('.eb-content').value=d.content||'';
    wrap.querySelector('.eb-title').value=d.title||'';
    wrap.querySelector('.eb-color').value=d.color||'#a1a1aa';
    wrap.querySelector('.eb-desc').value=d.description||'';
    wrap.querySelector('.eb-footer').value=d.footer||'';
    wrap.querySelector('.eb-image').value=d.image||'';
    syncEmbedPreview(wrap);
  });
}

function isModuleConfigured(group,settings){
  if(group.id==='backup')return true;
  return group.fields.some(f=>{
    const key=f[0],kind=f[2];
    const val=settings[key];
    if(kind==='toggle')return Number(val)===1;
    if(kind==='channel'||kind==='role'||kind==='text')return Boolean(val&&String(val).trim());
    return false;
  });
}

function renderSidebarModules(filterText=''){
  const container=document.getElementById('dynamic-module-nav');
  container.replaceChildren();
  const q=filterText.trim().toLowerCase();
  const allowedCategories=q
    ? ['START','SICHERHEIT','COMMUNITY','MUSIK_VOICE','SOCIAL','SUPPORT','SERVER','TEAM_DASHBOARD']
    : (dashboardMode==='team' ? ['TEAM_DASHBOARD'] : ['START','SICHERHEIT','COMMUNITY','MUSIK_VOICE','SOCIAL','SUPPORT','SERVER']);

  for(const cat of allowedCategories){
    const groups=FIELD_GROUPS.filter(g=>(g.category||'MODULE')===cat && (!q || g.title.toLowerCase().includes(q) || g.description.toLowerCase().includes(q)));
    if(!groups.length)continue;
    const title=document.createElement('div');
    title.className='nav-section-title';
    title.textContent=cat==='TEAM_DASHBOARD'?'TEAM-DASHBOARD (16)':`${cat} (${groups.length})`;
    container.append(title);

    const nav=document.createElement('nav');
    nav.className='nav';
    for(const g of groups){
      const btn=document.createElement('button');
      btn.type='button';
      btn.className='nav-btn'+(activeSubView==='module'&&activeModuleId===g.id?' active':'');
      const svgMarkup=CUSTOM_ROLE_SVGS[g.icon]||CUSTOM_ROLE_SVGS.overview;
      const tileCls=TILE_COLOR_CLASSES[g.icon]||'tile-gold';
      btn.innerHTML=`<span class="role-svg-badge ${tileCls}">${svgMarkup}</span><span>${g.title}</span>${isModuleConfigured(g,currentSettings)?'<span class="nav-badge" title="Aktiv"></span>':''}`;
      btn.addEventListener('click',()=>switchSubView('module',g.id));
      nav.append(btn);
    }
    container.append(nav);
  }
}

function updateOverviewStats(){
  let configuredCount=0;
  const catMap={};
  for(const g of FIELD_GROUPS){
    const cat=g.category==='TEAM_DASHBOARD'?'TEAM-DASH':g.category;
    if(!catMap[cat])catMap[cat]={total:0,active:0};
    catMap[cat].total++;
    if(isModuleConfigured(g,currentSettings)){
      configuredCount++;
      catMap[cat].active++;
    }
  }
  const pct=Math.round((configuredCount/FIELD_GROUPS.length)*100);
  document.getElementById('kpi-modules-ratio').textContent=`${configuredCount}/${FIELD_GROUPS.length}`;
  document.getElementById('module-status-summary').textContent=`${configuredCount} von ${FIELD_GROUPS.length} Modulen aktiv eingerichtet`;
  document.getElementById('module-progress-bar').style.width=`${pct}%`;

  const grid=document.getElementById('category-status-grid');
  grid.replaceChildren();
  for(const [cat,info] of Object.entries(catMap)){
    const div=document.createElement('div');
    div.className='cat-pill';
    div.innerHTML=`<span>${cat}</span><strong>${info.active}/${info.total}</strong>`;
    grid.append(div);
  }
}

function applyGuildMetaToActiveUI(name,icon){
  if(!selectedGuild)return;
  if(name)selectedGuild.name=name;
  if(icon!==undefined)selectedGuild.icon=icon;
  const listMatch=guilds.find(x=>String(x.id)===String(selectedGuild.id));
  if(listMatch){
    if(name)listMatch.name=name;
    if(icon!==undefined)listMatch.icon=icon;
    renderGuildChoices();
  }
  document.getElementById('selected-server-label').textContent=selectedGuild.name;
  const iconBox=document.getElementById('selected-server-icon');
  const src=iconUrl(selectedGuild);
  iconBox.innerHTML=src?`<img src="${src}" alt="">`:(selectedGuild.name||'?').slice(0,2).toUpperCase();
  document.getElementById('setup-guild-name').value=selectedGuild.name;
}

function switchSubView(view,moduleId=null){
  activeSubView=view;
  activeModuleId=moduleId;

  document.getElementById('servers-panel').hidden=view!=='servers';
  document.getElementById('overview-panel').hidden=view!=='overview';
  document.getElementById('setup-panel').hidden=view!=='setup';
  document.getElementById('module-panel').hidden=view!=='module';

  document.querySelectorAll('#general-nav .nav-btn').forEach(b=>b.classList.toggle('active',b.dataset.view===view));
  renderSidebarModules(document.getElementById('module-search').value);

  if(view==='servers'){
    document.getElementById('hero-title').textContent='Willkommen bei NXRS!';
    document.getElementById('hero-sub').textContent=`Dein All-in-One Discord Bot & Dashboard mit ${FIELD_GROUPS.length} Modulen · ${guilds.length} Server verfügbar`;
    document.getElementById('breadcrumb-title').textContent='Serverauswahl';
  } else if(view==='overview' && selectedGuild){
    document.getElementById('hero-title').textContent='Willkommen bei NXRS!';
    document.getElementById('hero-sub').textContent=`${selectedGuild.name} · Alle ${FIELD_GROUPS.length} Module & Team-Workspace`;
    document.getElementById('breadcrumb-title').textContent='Übersicht';
  } else if(view==='setup' && selectedGuild){
    document.getElementById('hero-title').textContent='Setup & Systemstatus';
    document.getElementById('hero-sub').textContent=`${selectedGuild.name} · Verbindung & Server-ID`;
    document.getElementById('breadcrumb-title').textContent='Setup';
  } else if(view==='module' && moduleId){
    const group=FIELD_GROUPS.find(g=>g.id===moduleId);
    if(!group)return;
    document.getElementById('hero-title').textContent=group.title;
    document.getElementById('hero-sub').textContent=group.description;
    document.getElementById('breadcrumb-title').textContent=group.title;
    applyTileStyle(document.getElementById('module-header-icon'),group.icon);
    document.getElementById('module-title').textContent=group.title;
    document.getElementById('module-description').textContent=group.description;
    document.querySelectorAll('.module-fields').forEach(s=>s.hidden=s.dataset.module!==moduleId);
    const activeWrap=document.querySelector(`.module-fields[data-module="${moduleId}"] .embed-builder-wrap`);
    if(activeWrap)syncEmbedPreview(activeWrap);
    updatePreviewChannelName();
    if(moduleId==='backup')loadServerBackups();
    if(moduleId==='tickets')renderTicketPanelsList();
    if(moduleId==='team_updates')renderTeamUpdatesList();
    if(moduleId==='team_absences')renderTeamAbsencesList();
    if(moduleId==='team_warns')renderTeamWarnsList();
  }
}

function chooseGuild(g){
  selectedGuild=g;
  document.getElementById('selected-server-label').textContent=g.name;
  const iconBox=document.getElementById('selected-server-icon');
  const src=iconUrl(g);
  iconBox.innerHTML=src?`<img src="${src}" alt="">`:(g.name||'?').slice(0,2).toUpperCase();

  document.getElementById('setup-guild-name').value=g.name;
  document.getElementById('setup-guild-id').value=g.id;

  document.getElementById('global-nav-section').hidden=true;
  document.getElementById('guild-nav-section').hidden=false;
  document.getElementById('dashboard-mode-switch').hidden=false;
  document.getElementById('sidebar-search-wrap').hidden=false;
  document.getElementById('sidebar-back-servers').hidden=false;

  closeServerMenu();
  switchSubView('overview');
  loadSettings(g.id);
  loadOverview(g.id);
}

function showServers(){
  selectedGuild=null;
  document.getElementById('selected-server-label').textContent='Server auswählen';
  document.getElementById('selected-server-icon').textContent='◎';
  document.getElementById('global-nav-section').hidden=false;
  document.getElementById('guild-nav-section').hidden=true;
  document.getElementById('dashboard-mode-switch').hidden=true;
  document.getElementById('sidebar-search-wrap').hidden=true;
  document.getElementById('sidebar-back-servers').hidden=true;
  switchSubView('servers');
  loadGuilds();
}

function renderGuildChoices(){
  const grid=document.getElementById('guild-grid');
  const menu=document.getElementById('server-menu');
  grid.replaceChildren();menu.replaceChildren();
  document.getElementById('guild-count-label').textContent=`${guilds.length} Server`;

  if(!guilds.length){
    const empty=document.createElement('div');empty.className='guild-placeholder';
    empty.textContent='Keine Server mit Administrator-Berechtigung gefunden.';
    grid.append(empty);return;
  }
  for(const g of guilds){
    const card=document.createElement('button');card.type='button';card.className='guild-card';
    card.append(avatarNode(g));
    const name=document.createElement('span');name.className='guild-name';name.textContent=g.name;card.append(name);
    if(g.configured){const badge=document.createElement('span');badge.className='guild-status';badge.textContent='Eingerichtet';card.append(badge)}
    card.addEventListener('click',()=>chooseGuild(g));
    grid.append(card);

    const opt=document.createElement('button');opt.type='button';opt.className='server-option';
    opt.append(avatarNode(g));
    const lbl=document.createElement('span');lbl.textContent=g.name;opt.append(lbl);
    opt.addEventListener('click',()=>chooseGuild(g));
    menu.append(opt);
  }
}

function updateLiveStatusLabel(state='live'){
  const el=document.getElementById('top-status');
  const dot=document.querySelector('.live-dot');
  if(!el)return;
  if(state==='syncing'){el.textContent='Live · synchronisiert…';if(dot)dot.style.background='#ffffff';return}
  if(dot)dot.style.background='#ffffff';
  if(!lastSyncTime){el.textContent='Live · 5s aktiv';return}
  const secAgo=Math.max(0,Math.floor((Date.now()-lastSyncTime)/1000));
  el.textContent=secAgo<=1?'Live · 5s (aktuell)':`Live · 5s (vor ${secAgo}s)`;
}

async function loadAuth(){
  try{
    const d=await api('/api/auth-status');
    statusPill('oauth-detail','oauth-bullet',d.oauth_client_configured?'OAuth Verbunden':'Demo-Modus (OAuth optional)',d.oauth_client_configured?'ok':'warn');
    statusPill('session-detail','session-bullet',d.authenticated?'Sitzung Aktiv':'Lokaler Test-Zugriff',d.authenticated?'ok':'warn');
  }catch(e){
    statusPill('oauth-detail','oauth-bullet','Nicht erreichbar','bad');
  }
  updateLiveStatusLabel();
}

async function loadGuilds(){
  try{
    const data=await api('/api/guilds');
    guilds=data.guilds||[];
    renderGuildChoices();
    if(activeSubView==='servers')document.getElementById('hero-sub').textContent=`Dein All-in-One Discord Bot & Dashboard mit ${FIELD_GROUPS.length} Modulen · ${guilds.length} Server verfügbar`;
    document.getElementById('guild-message').textContent=guilds.length?'Klicke auf einen Server, um das Dashboard zu öffnen.':'Bitte melde dich zuerst mit Discord an, um deine Server zu sehen.';
  }catch(e){
    document.getElementById('guild-message').textContent='Server konnten nicht geladen werden: '+e.message;
  }
}

async function loadOverview(guildId,silent=false){
  if(!silent){
    document.getElementById('kpi-members').textContent='…';
    document.getElementById('kpi-channels').textContent='…';
    document.getElementById('kpi-roles').textContent='…';
  }
  try{
    const d=await api(`/api/guilds/${encodeURIComponent(guildId)}/overview`);
    if(!selectedGuild || String(selectedGuild.id)!==String(guildId))return;
    latestOverviewData=d;
    document.getElementById('kpi-members').textContent=d.members;
    document.getElementById('kpi-channels').textContent=d.channels;
    document.getElementById('kpi-cat-badge').textContent=`${d.categories||0} Kat.`;
    document.getElementById('kpi-roles').textContent=d.roles;
    document.getElementById('kpi-join-pct').textContent=`${d.join_pct||'0.0%'} Join`;
    document.getElementById('kpi-leave-pct').textContent=`${d.leave_pct||'0.0%'} Leave`;
    document.getElementById('kpi-bot-state').textContent=d.bot_in_guild?'Online':'Bereit';
    document.getElementById('hero-connection-label').textContent=d.bot_in_guild?'Server verbunden':'Workspace aktiv';
    if(d.name || d.icon!==undefined)applyGuildMetaToActiveUI(d.name,d.icon);
  }catch(e){
    if(!silent){
      document.getElementById('kpi-members').textContent='—';
      document.getElementById('kpi-channels').textContent='—';
      document.getElementById('kpi-roles').textContent='—';
    }
  }
}

async function refreshChannelsAndRoles(guildId,silent=false){
  try{
    const [channelsData,rolesData]=await Promise.all([
      api(`/api/guilds/${encodeURIComponent(guildId)}/channels`),
      api(`/api/guilds/${encodeURIComponent(guildId)}/roles`)
    ]);
    if(!selectedGuild || String(selectedGuild.id)!==String(guildId))return;
    guildChannels=channelsData.channels||[];
    guildRoles=rolesData.roles||[];
    refreshOpenPickers();
    statusPill('guild-detail','guild-bullet','Server Bereit','ok');
  }catch(e){
    statusPill('guild-detail','guild-bullet','Laden fehlgeschlagen','bad');
    if(!silent)toast('Kanäle/Rollen konnten nicht geladen werden: '+e.message);
  }
}

async function loadSettings(guildId){
  try{
    const [channelsData,rolesData,settingsData]=await Promise.all([
      api(`/api/guilds/${encodeURIComponent(guildId)}/channels`),
      api(`/api/guilds/${encodeURIComponent(guildId)}/roles`),
      api(`/api/guilds/${encodeURIComponent(guildId)}/settings`)
    ]);
    guildChannels=channelsData.channels||[];
    guildRoles=rolesData.roles||[];
    const settings=settingsData.settings||{};
    currentSettings=settings;

    document.querySelectorAll('.ch-picker').forEach(picker=>setChannelPickerValue(picker,settings[picker.dataset.field]||''));
    document.querySelectorAll('.role-picker').forEach(picker=>setRolePickerValue(picker,settings[picker.dataset.field]||''));
    document.querySelectorAll('#guild-settings [name]').forEach(el=>{
      if(!DEFAULT_CHANNEL_FIELDS.includes(el.name) && !DEFAULT_ROLE_FIELDS.includes(el.name)){
        el.value=settings[el.name]??'';
      }
    });

    applyModuleEmbeds(settings.module_embeds);
    updatePremiumBadge();
    renderTicketPanelsList();
    renderTeamUpdatesList();
    renderTeamAbsencesList();
    renderTeamWarnsList();
    renderSidebarModules(document.getElementById('module-search').value);
    updateOverviewStats();
    lastSyncTime=Date.now();
    updateLiveStatusLabel('live');
    statusPill('guild-detail','guild-bullet','Server Bereit','ok');
  }catch(e){
    statusPill('guild-detail','guild-bullet','Laden fehlgeschlagen','bad');
    toast('Einstellungen konnten nicht geladen werden: '+e.message);
  }
}

async function persistCurrentSettings(successToastMsg='Einstellungen gespeichert.'){
  if(!selectedGuild)return;
  const formPayload=Object.fromEntries(new FormData(document.getElementById('guild-settings')).entries());
  const merged={...currentSettings,...formPayload};
  for(const k of BOOL_KEYS)merged[k]=Number(merged[k]||0);
  for(const k of INT_KEYS)merged[k]=Number(merged[k]||0);
  merged.module_embeds=collectModuleEmbeds();

  const res=await api(`/api/guilds/${encodeURIComponent(selectedGuild.id)}/settings`,{
    method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(merged)
  });
  currentSettings=res.settings||merged;
  updatePremiumBadge();
  renderSidebarModules(document.getElementById('module-search').value);
  updateOverviewStats();
  if(activeModuleId==='backup')loadServerBackups();
  toast(successToastMsg);
}

async function syncDiscordNow(notify=false){
  if(syncInFlight)return;
  syncInFlight=true;
  updateLiveStatusLabel('syncing');
  const safetyTimer=setTimeout(()=>{syncInFlight=false;updateLiveStatusLabel('live')},12000);
  try{
    if(selectedGuild){
      const tasks=[refreshChannelsAndRoles(selectedGuild.id,true),loadOverview(selectedGuild.id,true)];
      if(activeModuleId==='backup'&&!isUserTyping())tasks.push(loadServerBackups());
      await Promise.all(tasks);
    }else if(activeSubView==='servers'){
      await loadGuilds();
    }
    lastSyncTime=Date.now();
    if(notify)toast('Discord-Daten & Kanäle live synchronisiert.');
  }catch(e){
    if(notify)toast('Live-Sync fehlgeschlagen: '+e.message);
  }finally{
    clearTimeout(safetyTimer);syncInFlight=false;updateLiveStatusLabel('live');
  }
}

setInterval(()=>{if(!document.hidden)syncDiscordNow(false)},5000);
setInterval(()=>{if(!document.hidden && !syncInFlight)updateLiveStatusLabel('live')},1000);
document.addEventListener('visibilitychange',()=>{if(!document.hidden)syncDiscordNow(false)});

document.getElementById('sync-now-btn').addEventListener('click',()=>syncDiscordNow(true));
document.getElementById('setup-sync-now-btn').addEventListener('click',()=>syncDiscordNow(true));
document.getElementById('server-toggle').addEventListener('click',openServerMenu);
document.getElementById('sidebar-back-servers').addEventListener('click',showServers);
document.getElementById('nav-servers-btn').addEventListener('click',showServers);
document.getElementById('overview-manage-btn').addEventListener('click',()=>switchSubView('module','welcome'));
document.querySelectorAll('#general-nav .nav-btn').forEach(b=>b.addEventListener('click',()=>switchSubView(b.dataset.view)));
document.querySelectorAll('.quick-btn[data-quick]').forEach(b=>b.addEventListener('click',()=>switchSubView('module',b.dataset.quick)));
document.getElementById('module-search').addEventListener('input',e=>renderSidebarModules(e.target.value));

document.getElementById('guild-settings').addEventListener('submit',async e=>{
  e.preventDefault();
  if(!selectedGuild)return;
  const button=e.currentTarget.querySelector('button[type="submit"]');
  button.disabled=true;button.textContent='Wird gespeichert…';
  try{
    await persistCurrentSettings('Einstellungen & Embeds gespeichert.');
    document.getElementById('save-message').textContent='Erfolgreich gespeichert & live synchronisiert.';
  }catch(err){
    document.getElementById('save-message').textContent='Speichern fehlgeschlagen: '+err.message;
    toast('Speichern fehlgeschlagen.');
  }finally{
    button.disabled=false;button.textContent='Einstellungen speichern';
  }
});

loadAuth();
loadGuilds();
const params=new URLSearchParams(location.search);
if(params.get('login_error'))toast('Discord-Anmeldung fehlgeschlagen. OAuth-Einstellungen prüfen.');
if(params.get('login_success')){toast('Erfolgreich angemeldet.');history.replaceState({},'',location.pathname)}
</script></body></html>"""

if __name__ == "__main__":
    from waitress import serve
    serve(app, host="0.0.0.0", port=int(os.getenv("SERVER_PORT", os.getenv("PORT", "5000"))))
