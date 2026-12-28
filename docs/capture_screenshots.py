"""Retake the screenshots of docs/user-guide.md.

Needs both dev servers running (backend on 8000, frontend on 5173), the demo data
(create_demo_users, create_demo_organisation, create_demo_classification,
create_demo_fonctions, create_demo_types_contrat, create_demo_pieces, create_demo_sorties,
create_demo_banques, create_demo_parametres, create_demo_agents, create_demo_baremes,
create_demo_calcul, create_demo_periodes, create_demo_elements,
create_demo_virements, create_demo_prets, create_demo_decomptes, create_demo_envois,
create_demo_tarifs, create_demo_bons, create_demo_factures) and Google Chrome;
pdftoppm (Poppler) for the payslip.
From the repository root:

    uv run --no-project --with playwright python docs/capture_screenshots.py

Pass screenshot names (without .png) to retake only those, e.g. `... 05-password 12-sites`.
The editing shots (14p to 14s) only submit forms the server refuses, but take them against the
scratch servers anyway (SYRH_BASE=http://localhost:5174, see the phase 1.9 validation).
The demo password is read from demo-users.md.
"""

import os
import re
import subprocess
import sys
from datetime import date, timedelta
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

REPO = Path(__file__).resolve().parent.parent
OUT = REPO / "docs" / "screenshots"
# SYRH_BASE points at another frontend, such as the scratch one used for the editing shots.
BASE = os.environ.get("SYRH_BASE", "http://localhost:5173")
PASSWORD = re.search(r"`(Demo-[^`]+)`", (REPO / "demo-users.md").read_text()).group(1)

OUT.mkdir(parents=True, exist_ok=True)
only = set(sys.argv[1:])
restent = set(only)


def fini(name: str) -> None:
    """Stops once every screenshot asked for by name is taken."""
    print("saved", name)
    if only:
        restent.discard(name)
        if not restent:
            sys.exit()


def shot(page: Page, name: str, full_page: bool = False, **kw) -> None:
    if only and name not in only:
        return
    page.wait_for_timeout(400)
    page.screenshot(path=str(OUT / f"{name}.png"), full_page=full_page, **kw)
    fini(name)


def tall(page: Page, name: str) -> None:
    if only and name not in only:
        return
    page.wait_for_timeout(400)
    size = page.viewport_size
    height = page.evaluate("document.documentElement.scrollHeight")
    page.set_viewport_size({"width": size["width"], "height": max(height, size["height"])})
    page.wait_for_timeout(300)
    height = page.evaluate("document.documentElement.scrollHeight")
    page.set_viewport_size({"width": size["width"], "height": height})
    page.wait_for_timeout(300)
    page.screenshot(path=str(OUT / f"{name}.png"))
    page.set_viewport_size(size)
    fini(name)


def store_set(page: Page, store: str, js_assign: str) -> None:
    """Set Pinia state directly, e.g. a date the picker would need many clicks to reach."""
    page.evaluate(
        f"""() => {{
        const pinia = document.querySelector('#app').__vue_app__.config.globalProperties.$pinia;
        const s = pinia._s.get('{store}');
        {js_assign}
    }}"""
    )


def grid_row(page: Page, text: str):
    return page.locator("[data-test=classification] tbody tr", has_text=text).first


HIDE_DEVTOOLS = "#__vue-devtools-container__, [id^=__vue-devtools] { display: none !important }"


def login(page: Page, username: str) -> None:
    page.goto(f"{BASE}/connexion")
    page.fill("#username", username)
    page.fill("#password", PASSWORD)
    page.get_by_role("button", name="Se connecter").click()
    page.wait_for_url(re.compile(re.escape(BASE) + r"/(?!connexion)"))
    page.wait_for_load_state("networkidle")


def logout(page: Page) -> None:
    page.context.clear_cookies()


with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome")
    ctx = browser.new_context(
        viewport={"width": 1366, "height": 860},
        device_scale_factor=1.5,
        locale="fr-FR",
        color_scheme="light",
    )
    ctx.add_init_script(
        "addEventListener('DOMContentLoaded', () => { const st = document.createElement('style');"
        f" st.textContent = '{HIDE_DEVTOOLS}';"
        " document.head.appendChild(st); });"
    )
    page = ctx.new_page()

    # The second factor and the inactivity (roadmap 9.4). On their own, against a backend started with
    # SYRH_DOUBLE_AUTHENTIFICATION=True; reset demo.social afterwards.
    if {"221-activation", "222-inactivite"} & only:
        page.goto(f"{BASE}/connexion")
        page.fill("#username", "demo.social")
        page.fill("#password", PASSWORD)
        page.get_by_role("button", name="Se connecter").click()
        page.locator("[data-test=qr]").wait_for()
        shot(page, "221-activation")
        page.clock.install()
        login(page, "demo.formation")
        page.clock.fast_forward(29 * 60_000 + 5000)
        page.get_by_text("Êtes-vous toujours là").wait_for()
        shot(page, "222-inactivite")
        browser.close()
        raise SystemExit

    # --- Sign in -----------------------------------------------------------
    page.goto(f"{BASE}/connexion")
    page.wait_for_load_state("networkidle")
    shot(page, "01-login")

    page.fill("#username", "demo.direction")
    page.fill("#password", "mauvais-mot-de-passe")
    page.get_by_role("button", name="Se connecter").click()
    page.locator("[data-test=error]").wait_for()
    shot(page, "02-login-error")

    # --- Dashboard and navigation (Direction RH sees every business module) --
    login(page, "demo.direction")
    shot(page, "03-dashboard")
    tall(page, "03b-dashboard-full")

    page.get_by_role("button", name=re.compile("Compte de")).click()
    page.locator("#user-menu").wait_for()
    shot(page, "04-user-menu")
    page.keyboard.press("Escape")

    page.goto(f"{BASE}/compte/mot-de-passe")
    page.wait_for_load_state("networkidle")
    shot(page, "05-password")

    # --- Months of pay, read by the Direction RH (pay period, roadmap 6.3) -------------------
    page.goto(f"{BASE}/paie")
    page.locator("[data-test=periodes] tbody tr", has_text="Clôturée").first.locator(
        "[data-test=periode-voir]"
    ).click()
    page.locator("[data-test=periode-decision]").first.wait_for()
    tall(page, "129-paie-periodes")

    # --- The month's calculation (base salary, roadmap 6.4) ----------------------------------
    page.locator("[data-test=tab-calcul]").click()
    row = page.locator("[data-test=calcul] tbody tr", has_text="Lukusa")
    row.wait_for()
    page.wait_for_load_state("networkidle")
    tall(page, "131-paie-calcul")
    row.locator("[data-test=calcul-voir]").click()
    page.locator("[data-test=calcul-periode]").first.wait_for()
    shot(page, "132-paie-calcul-agent")
    page.keyboard.press("Escape")
    page.locator("[data-test=calcul-dialog]").wait_for(state="detached")
    row = page.locator("[data-test=calcul] tbody tr").filter(
        has=page.locator("[data-test=calcul-maladie]")
    )
    row.first.locator("[data-test=calcul-voir]").click()
    page.locator("[data-test=calcul-periode]").first.wait_for()
    shot(page, "133-paie-calcul-maladie")
    page.keyboard.press("Escape")
    page.locator("[data-test=calcul-dialog]").wait_for(state="detached")
    row = page.locator("[data-test=calcul] tbody tr", has_text="Kitenge")
    row.locator("[data-test=calcul-voir]").click()
    page.locator("[data-test=calcul-net]").scroll_into_view_if_needed()
    shot(page, "136-paie-calcul-cnss")
    page.keyboard.press("Escape")
    page.locator("[data-test=calcul-dialog]").wait_for(state="detached")
    # Overtime, an interim and a deduction by decision (variable items, roadmap 6.9).
    row = page.locator("[data-test=calcul] tbody tr", has_text="Ilunga Banza")
    row.locator("[data-test=calcul-voir]").click()
    page.locator("[data-test=calcul-interims]").scroll_into_view_if_needed()
    page.locator("[data-test=calcul-brut]").scroll_into_view_if_needed()
    shot(page, "138-paie-calcul-variables")
    page.keyboard.press("Escape")
    page.locator("[data-test=calcul-dialog]").wait_for(state="detached")
    # The CNSS of the months before the affiliation, then a closed month (payroll run, roadmap 6.10).
    row = page.locator("[data-test=calcul] tbody tr", has_text="Tshimanga Kalonji")
    row.locator("[data-test=calcul-voir]").click()
    page.locator("[data-test=calcul-net]").scroll_into_view_if_needed()
    shot(page, "143-paie-calcul-rattrapage")
    page.keyboard.press("Escape")
    page.locator("[data-test=calcul-dialog]").wait_for(state="detached")
    page.locator("[data-test=calcul-mois]").click()
    page.get_by_role("option", name=re.compile("clôturée")).first.click()
    page.locator("[data-test=calcul-nature]", has_text="Chiffres enregistrés").wait_for()
    page.wait_for_load_state("networkidle")
    tall(page, "142-paie-calcul-enregistre")

    # --- Pay items, read by the Direction RH (pay items, roadmap 6.1) ------------
    page.locator("[data-test=tab-rubriques]").click()
    page.locator("[data-test=rubriques] tbody tr", has_text="SAL-BASE").wait_for()
    page.wait_for_load_state("networkidle")
    tall(page, "126-paie-rubriques")

    # --- Pay scales (pay scales, roadmap 6.2) ----------------------------------------------
    page.locator("[data-test=tab-baremes]").click()
    row = page.locator("[data-test=baremes] tbody tr", has_text="SAL-BASE")
    row.locator("[data-test=bareme-voir]").click()
    page.locator("[data-test=bareme-valeurs]").wait_for()
    page.wait_for_load_state("networkidle")
    tall(page, "127-paie-baremes")

    if not only or "128-bareme-nouvelle-version" in only:
        logout(page)
        login(page, "demo.remuneration")
        page.goto(f"{BASE}/paie")
        page.locator("[data-test=tab-baremes]").click()
        row = page.locator("[data-test=baremes] tbody tr", has_text="SAL-BASE")
        row.locator("[data-test=bareme-voir]").click()
        page.locator("[data-test=bareme-nouvelle]").click()
        page.locator("[data-test=bareme-grades] input").first.wait_for()
        page.wait_for_load_state("networkidle")
        shot(page, "128-bareme-nouvelle-version")
        page.keyboard.press("Escape")
        logout(page)
        login(page, "demo.direction")

    # The payslip, as a picture of its PDF, and its header (payslip, roadmap 6.11).
    if not only or {"144-bulletin", "145-paie-en-tetes", "146-paie-en-tete-nouveau"} & only:
        logout(page)
        login(page, "demo.remuneration")
        page.goto(f"{BASE}/paie")
        page.locator("[data-test=tab-calcul]").click()
        page.locator("[data-test=calcul-mois]").click()
        page.get_by_role("option", name=re.compile("clôturée")).first.click()
        row = page.locator("[data-test=calcul] tbody tr", has_text="Lukusa")
        with page.expect_download() as attendu:
            row.locator("[data-test=bulletin-agent]").click()
        if not only or "144-bulletin" in only:
            subprocess.run(
                ["pdftoppm", "-r", "110", "-png", "-singlefile", attendu.value.path(),
                 OUT / "144-bulletin"],
                check=True,
            )  # fmt: skip
            print("saved 144-bulletin")
        page.locator("[data-test=tab-en-tetes]").click()
        page.locator("[data-test=en-tete-adresse]").first.wait_for()
        shot(page, "145-paie-en-tetes")
        page.locator("[data-test=en-tete-ajouter]").click()
        page.locator("#en-tete-date input, input#en-tete-date").fill(
            (date.today().replace(day=1) + timedelta(days=32)).replace(day=1).strftime("%d/%m/%Y")
        )
        page.locator("[data-test=en-tete-saisie-adresse]").click()
        shot(page, "146-paie-en-tete-nouveau")
        page.keyboard.press("Escape")
        logout(page)
        login(page, "demo.direction")

    # The items of the month, typed by Rémunération (typed items, roadmap 6.21).
    elements = {"139-paie-elements", "140-paie-calcul-elements", "141-paie-element-ajouter"}
    if not only or elements & only:
        logout(page)
        login(page, "demo.remuneration")
        page.goto(f"{BASE}/paie")
        page.locator("[data-test=tab-elements]").click()
        page.locator("[data-test=elements] tbody tr", has_text="Mbala").first.wait_for()
        page.wait_for_load_state("networkidle")
        tall(page, "139-paie-elements")
        page.locator("[data-test=elements-ajouter]").click()
        page.locator("[data-test=saisie-rubrique]").click()
        page.get_by_role("option", name=re.compile("Indemnité de mission")).click()
        for nom in ("Kabeya", "Kalala"):
            page.locator("#saisie-agents").press_sequentially(nom)
            page.locator(".p-autocomplete-option", has_text=nom).click()
        page.locator("#saisie-quantite").press_sequentially("2")
        page.locator("#saisie-taux").press_sequentially("25")
        page.locator("#saisie-motif").fill("Mission à Boma, 2 jours")
        shot(page, "141-paie-element-ajouter")
        page.keyboard.press("Escape")
        page.goto(f"{BASE}/paie")
        page.locator("[data-test=tab-calcul]").click()
        row = page.locator("[data-test=calcul] tbody tr", has_text="Mbala")
        row.locator("[data-test=calcul-voir]").click()
        page.locator("[data-test=calcul-element-gain]").first.scroll_into_view_if_needed()
        page.locator("[data-test=calcul-net]").scroll_into_view_if_needed()
        shot(page, "140-paie-calcul-elements")
        page.keyboard.press("Escape")
        logout(page)
        login(page, "demo.direction")

    # The adjustments of the closed months (retroactive adjustments, roadmap 6.14).
    rappels = {"155-paie-rappels", "156-paie-rappels-agent"}
    if not only or rappels & only:
        logout(page)
        login(page, "demo.remuneration")
        page.goto(f"{BASE}/paie")
        page.locator("[data-test=tab-calcul]").click()
        page.locator("[data-test=calcul-rappels]").wait_for()
        page.locator("[data-test=calcul-search]").fill("Tshibangu")
        page.locator("[data-test=calcul-rappels]").scroll_into_view_if_needed()
        page.evaluate("window.scrollBy(0, 400)")
        shot(page, "155-paie-rappels")
        page.locator("[data-test=calcul-voir]").first.click()
        page.locator("[data-test=calcul-rappel-mois]").first.wait_for()
        page.locator("[data-test=calcul-rappel-ligne]").last.scroll_into_view_if_needed()
        shot(page, "156-paie-rappels-agent")
        page.keyboard.press("Escape")
        logout(page)
        login(page, "demo.direction")

    # The control report and the justification of its anomaly (control report, roadmap 6.12).
    controle = {"147-paie-controle", "148-paie-controle-justifier", "150-paie-controle-agent"}
    if not only or controle & only:
        logout(page)
        login(page, "demo.remuneration")
        page.goto(f"{BASE}/paie")
        page.locator("[data-test=tab-controle]").click()
        row = page.locator("[data-test=controle-ecarts] tbody tr", has_text="Lukusa")
        row.wait_for()
        page.wait_for_load_state("networkidle")
        shot(page, "147-paie-controle")
        row.locator("button").first.click()
        page.locator("[data-test=controle-rubriques]").scroll_into_view_if_needed()
        shot(page, "150-paie-controle-agent")
        page.evaluate("window.scrollTo(0, 0)")
        page.locator("[data-test=controle-voir-anomalies]").click()
        page.locator("[data-test=controle-justifier]").first.click()
        page.locator("[data-test=justification-motif]").fill(
            "Engagée en 2018 selon son premier contrat, retrouvé au dossier. "
            "Date corrigée par Gestion de carrière."
        )
        shot(page, "148-paie-controle-justifier")
        page.keyboard.press("Escape")
        logout(page)
        login(page, "demo.direction")

    # The bank accounts and the transfers (bank transfer, roadmap 6.13). Nothing is submitted.
    virements = {"151-paie-comptes", "152-paie-compte-saisir", "153-paie-virements",
                 "154-paie-virement-retour"}  # fmt: skip
    if not only or virements & only:
        logout(page)
        login(page, "demo.chef-remuneration")
        page.goto(f"{BASE}/paie")
        page.locator("[data-test=tab-comptes]").click()
        page.locator("[data-test=comptes] tbody tr", has_text="Bahati").wait_for()
        shot(page, "151-paie-comptes")
        page.locator("[data-test=comptes-recherche]").fill("Tshimanga Kalonji")
        page.locator("[data-test=compte-ouvrir]").first.click()
        page.locator("[data-test=compte-banque]").click()
        page.get_by_role("option", name=re.compile("Fleuve")).click()
        page.locator("[data-test=compte-numero]").fill("05100 0210002 18")
        shot(page, "152-paie-compte-saisir")
        page.goto(f"{BASE}/paie")
        page.locator("[data-test=tab-virements]").click()
        page.locator("[data-test=virements-totaux]").wait_for()
        shot(page, "153-paie-virements")
        # The oldest closed month has an order.
        page.locator("[data-test=virements-mois]").click()
        page.get_by_role("option", name=re.compile("clôturée")).last.click()
        page.locator("[data-test=ordre-ouvrir]").first.click()
        page.locator("[data-test=ordre-recherche]").fill("Mwamba")
        page.locator("[data-test=retour-ouvrir]").first.click()
        page.locator("[data-test=retour-motif]").fill("Numéro inconnu, selon l'avis de la banque.")
        shot(page, "154-paie-virement-retour")
        page.keyboard.press("Escape")
        logout(page)
        login(page, "demo.direction")

    # The loans and the advances (advances and loans, roadmap 6.15). Nothing is submitted.
    prets = {"157-paie-prets", "158-paie-pret-saisir", "159-paie-pret-changer",
             "160-paie-calcul-prets"}  # fmt: skip
    if not only or prets & only:
        logout(page)
        login(page, "demo.remuneration")
        page.goto(f"{BASE}/paie")
        page.locator("[data-test=tab-prets]").click()
        page.locator("[data-test=prets] tbody tr", has_text="Kalala").first.wait_for()
        shot(page, "157-paie-prets")
        page.locator("[data-test=prets-ajouter]").click()
        page.locator("[data-test=pret-agent]").click()
        page.get_by_role("option", name=re.compile("Lokwa")).click()
        page.locator("#pret-montant").fill("1000")
        page.locator("#pret-mois").fill("3")
        page.locator("[data-test=pret-motif]").fill("Prêt social, décision DEC/DG/2026/210")
        shot(page, "158-paie-pret-saisir")
        page.keyboard.press("Escape")
        page.locator("[data-test=prets-recherche]").fill("Mwamba")
        page.locator("[data-test=pret-voir]").first.click()
        page.locator("[data-test=pret-changer]").click()
        page.locator("[data-test=changement-genre]").click()
        page.get_by_role("option", name="Remboursement anticipé").click()
        page.locator("#changement-montant").fill("500")
        page.locator("[data-test=changement-motif]").fill("Versement à la caisse, reçu 0412")
        shot(page, "159-paie-pret-changer")
        page.keyboard.press("Escape")
        page.goto(f"{BASE}/paie")
        page.locator("[data-test=tab-calcul]").click()
        page.locator("[data-test=calcul-search]").fill("Kalala")
        page.locator("[data-test=calcul-voir]").first.click()
        page.locator("[data-test=calcul-pret]").first.wait_for()
        page.locator("[data-test=calcul-net]").scroll_into_view_if_needed()
        shot(page, "160-paie-calcul-prets")
        page.keyboard.press("Escape")
        logout(page)
        login(page, "demo.direction")

    # The final settlements (final settlement, roadmap 6.16). Nothing is submitted.
    decomptes = {"161-paie-decomptes", "162-paie-decompte-saisir", "163-paie-decompte-voir",
                 "164-paie-calcul-decompte"}  # fmt: skip
    if not only or decomptes & only:
        logout(page)
        login(page, "demo.remuneration")
        page.goto(f"{BASE}/paie")
        page.locator("[data-test=tab-decomptes]").click()
        page.locator("[data-test=decomptes] tbody tr", has_text="Mavungu").first.wait_for()
        shot(page, "161-paie-decomptes")
        page.locator("[data-test=decompte-preparer]").first.click()
        page.locator("[data-test=decompte-net]").wait_for()
        page.locator("[data-test=decompte-ajouter]").click()
        page.locator("[data-test=decompte-rubrique]").click()
        page.get_by_role("option", name="Indemnité de fin de service").click()
        page.locator("input[id^=decompte-montant]").fill("1200")
        page.locator("[data-test=decompte-raison]").fill("Décision DEC/DG/2026/218")
        page.locator("[data-test=decompte-ligne]", has_text="fin de service").wait_for()
        tall(page, "162-paie-decompte-saisir")
        page.keyboard.press("Escape")
        page.locator("[data-test=decomptes-recherche]").fill("Mavungu")
        page.locator("[data-test=decompte-voir]").first.click()
        page.locator("[data-test=decompte-net]").wait_for()
        shot(page, "163-paie-decompte-voir")
        page.keyboard.press("Escape")
        page.locator("[data-test=tab-calcul]").click()
        page.locator("[data-test=calcul-search]").fill("Mavungu")
        page.locator("[data-test=calcul-voir]").first.click()
        page.locator("[data-test=calcul-decompte-final]").wait_for()
        shot(page, "164-paie-calcul-decompte")
        page.keyboard.press("Escape")
        logout(page)
        login(page, "demo.direction")

    # The registers and the returns of a closed month (registers and returns, roadmap 6.17).
    etats = {"165-paie-etats-journal": "Journal de paie", "166-paie-etats-livre": "Livre de paie",
             "167-paie-etats-recapitulatif": "Récapitulatif par rubrique et par service",
             "168-paie-declaration-cnss": "Déclaration CNSS"}  # fmt: skip
    if not only or set(etats) & only:
        logout(page)
        login(page, "demo.remuneration")
        page.goto(f"{BASE}/paie")
        page.locator("[data-test=tab-etats]").click()
        for nom, document in etats.items():
            page.locator("[data-test=etats-code]").click()
            page.get_by_role("option", name=document).click()
            page.wait_for_load_state("networkidle")
            page.locator("[data-test=etat-ligne]").first.wait_for()
            shot(page, nom)
        logout(page)
        login(page, "demo.direction")

    # The bank loans (bank loan deductions, roadmap 6.19). Nothing is submitted. 170 needs a month
    # whose closing is submitted with a bank loan withheld: the demo leaves December open, so it is
    # skipped until December is closed by hand.
    bancaires = {"169-paie-pret-bancaire-saisir", "170-paie-etats-banque"}
    if not only or bancaires & only:
        logout(page)
        login(page, "demo.remuneration")
        page.goto(f"{BASE}/paie")
        page.locator("[data-test=tab-prets]").click()
        page.locator("[data-test=prets-ajouter]").click()
        page.locator("[data-test=pret-nature]").get_by_text("Prêt bancaire").click()
        page.locator("[data-test=pret-agent]").click()
        page.get_by_role("option", name=re.compile("Lokwa")).click()
        page.locator("[data-test=pret-banque]").click()
        page.get_by_role("option", name=re.compile("TRC")).click()
        page.locator("[data-test=pret-reference]").fill("TC/2025/77")
        page.locator("[data-test=pret-courrier]").set_input_files(
            {"name": "Courrier TRC.pdf", "mimeType": "application/pdf", "buffer": b"%PDF-1.4\n"}
        )
        page.locator("#pret-montant").fill("900")
        page.locator("#pret-mois").fill("6")
        page.locator("[data-test=pret-motif]").fill("Courrier du Trésor Crédit du 02/12/2026")
        tall(page, "169-paie-pret-bancaire-saisir")
        page.keyboard.press("Escape")
        page.goto(f"{BASE}/paie")
        page.locator("[data-test=tab-etats]").click()
        page.locator("[data-test=etats-code]").click()
        page.get_by_role("option", name="Retenues pour prêts bancaires").click()
        page.wait_for_load_state("networkidle")
        if page.locator("[data-test=etat-ligne]").count():
            shot(page, "170-paie-etats-banque")
        logout(page)
        login(page, "demo.direction")

    # The mail account and the payslips by email (payslips by email, roadmap 6.20). Nothing is sent:
    # the confirmation is closed. 172 needs a payslip left to send, as create_demo_envois leaves.
    courriel = {"171-messagerie", "172-paie-envois", "173-paie-envoi-confirmer"}
    if not only or courriel & only:
        logout(page)
        login(page, "demo.admin")
        page.goto(f"{BASE}/messagerie")
        page.locator("[data-test=messagerie-source]").wait_for()
        tall(page, "171-messagerie")
        logout(page)
        login(page, "demo.remuneration")
        page.goto(f"{BASE}/paie")
        envois = page.locator("[data-test=envois]")
        if envois.count() == 0:
            page.locator("[data-test=periodes] tbody tr", has_text="Décembre").locator(
                "[data-test=periode-voir]"
            ).click()
        envois.locator("[data-test=envois-totaux]").wait_for()
        envois.locator("[data-test=envois-detail]").click()
        page.wait_for_timeout(400)
        envois.scroll_into_view_if_needed()
        shot(page, "172-paie-envois")
        if page.locator("[data-test=envois-envoyer]").count():
            page.locator("[data-test=envois-envoyer]").click()
            page.locator("[data-test=envois-dialog]").wait_for()
            shot(page, "173-paie-envoi-confirmer")
            page.keyboard.press("Escape")
        logout(page)
        login(page, "demo.direction")

    # Social: the providers (roadmap 7.1), on the data of create_demo_prestataires. Nothing is saved.
    social = {
        "179-social-prestataires",
        "180-social-fiche",
        "181-social-nouveau",
        "182-social-tarifs",
        "183-social-changements",
        "184-social-import",
        "185-social-import-erreurs",
        "186-social-bons",
        "187-social-bon-nouveau",
        "188-social-urgence",
        "189-social-urgence-rejetee",
        "190-social-bon-imprime",
        "191-social-bon-verifier",
        "192-social-bon-papier",
        "193-social-bon-utilise",
    }
    if social & only:
        logout(page)
        login(page, "demo.social")
        page.goto(f"{BASE}/social")
        page.locator("[data-test=prestataire]").first.wait_for()
        shot(page, "179-social-prestataires")
        page.locator("[data-test=prestataire]", has_text="Hôpital du Fleuve").click()
        page.locator("[data-test=fiche]").wait_for()
        shot(page, "180-social-fiche")
        page.keyboard.press("Escape")
        page.locator("[data-test=fiche]").wait_for(state="detached")
        page.locator("[data-test=prestataires-ajouter]").click()
        page.locator("[data-test=prestataire-dialog]").wait_for()
        shot(page, "181-social-nouveau")
        page.keyboard.press("Escape")

        # The price lists (roadmap 7.2), on the data of create_demo_tarifs. SYRH_TARIFS is a folder
        # with bon.xlsx and faux.xlsx, written by fichier_tarifs_demo. Nothing is saved.
        page.locator("[data-test=prestataire-dialog]").wait_for(state="detached")
        page.locator("[data-test=tab-tarifs]").click()
        page.locator("[data-test=tarifs-prestataire]").click()
        page.get_by_role("option", name="Hôpital du Fleuve").click()
        page.locator("[data-test=acte-corriger]").first.wait_for()
        shot(page, "182-social-tarifs")
        page.locator("[data-test=tarifs-vue]").get_by_text("Changements").click()
        page.locator("[data-test=ecarts]").wait_for()
        shot(page, "183-social-changements")
        if dossier := os.environ.get("SYRH_TARIFS"):
            page.locator("[data-test=tarifs-nouvelle]").click()
            debut = page.locator("[data-test=nouvelle-date] input")
            debut.fill(f"01/01/{date.today().year + 1}")
            debut.press("Tab")
            for fichier, attendu, nom in (
                ("bon.xlsx", "ecarts", "184-social-import"),
                ("faux.xlsx", "nouvelle-erreurs", "185-social-import-erreurs"),
            ):
                page.locator("[data-test=nouvelle-fichier]").set_input_files(
                    Path(dossier) / fichier
                )
                page.locator("[data-test=nouvelle-valider]").click()
                page.locator(f"[data-test=nouvelle-dialog] [data-test={attendu}]").wait_for()
                shot(page, nom)
            page.keyboard.press("Escape")
            page.locator("[data-test=nouvelle-dialog]").wait_for(state="detached")

        # The care vouchers (roadmap 7.3), on the data of create_demo_bons. Nothing is saved.
        def option(champ: str, nom: str) -> None:
            page.locator(f"[data-test={champ}]").click()
            page.get_by_role("option", name=nom).first.click()

        def agent(matricule: str) -> None:
            page.locator("[data-test=bon-agent] input").fill(matricule)
            page.get_by_role("option", name=matricule).click()
            page.locator("[data-test=bon-beneficiaire]").wait_for()

        page.locator("[data-test=tab-bons]").click()
        page.locator("[data-test=bon]").first.wait_for()
        shot(page, "186-social-bons")
        page.locator("[data-test=bons-nouveau]").click()
        agent("ARPTC/0003/2010")
        option("bon-beneficiaire", "Esther")
        option("bon-prestataire", "Centre médical des Baobabs")
        option("bon-type", "Consultation")
        page.locator("[data-test=bon-validite]").wait_for()
        shot(page, "187-social-bon-nouveau")
        page.locator("[data-test=bon-dialog]").get_by_role("button", name="Annuler").click()
        page.locator("[data-test=bon-dialog]").wait_for(state="detached")
        page.locator("[data-test=bons-urgence]").click()
        soins = page.locator("[data-test=bon-date-soins] input")
        soins.fill((date.today() - timedelta(days=2)).strftime("%d/%m/%Y"))
        soins.press("Tab")
        agent("ARPTC/0001/2008")
        option("bon-beneficiaire", "Sarah")
        option("bon-prestataire", "Hôpital du Fleuve")
        option("bon-type", "Consultation")
        page.locator("[data-test=bon-motif]").fill("Forte fièvre un dimanche, service fermé")
        shot(page, "188-social-urgence")
        page.locator("[data-test=bon-dialog]").get_by_role("button", name="Annuler").click()
        page.locator("[data-test=bon-dialog]").wait_for(state="detached")
        page.locator("tr", has_text="Rejetée").locator("[data-test=bon]").click()
        page.locator("[data-test=bon-fiche]").wait_for()
        shot(page, "189-social-urgence-rejetee")
        page.keyboard.press("Escape")
        page.locator("[data-test=bon-fiche]").wait_for(state="detached")
        page.locator("tr", has_text="Utilisé").filter(has_not_text="Urgence").locator(
            "[data-test=bon]"
        ).first.click()
        page.locator("[data-test=bon-sort]").wait_for()
        shot(page, "193-social-bon-utilise")
        page.keyboard.press("Escape")
        page.locator("[data-test=bon-fiche]").wait_for(state="detached")
        # A voucher printed, once more at each run: only the paper gives its code.
        page.locator("tr", has_text="Esther").locator("[data-test=bon]").first.click()
        page.locator("[data-test=bon-imprimer]").wait_for()
        deja = "Réimprimer" in page.locator("[data-test=bon-imprimer]").inner_text()
        with page.expect_download() as papier:
            page.locator("[data-test=bon-imprimer]").click()
            if deja:
                page.locator("[data-test=bon-duplicata]").click()
        pdf = papier.value.path()
        page.locator("[data-test=bon-imprimer]", has_text="Réimprimer").wait_for()
        shot(page, "190-social-bon-imprime")
        if not only or "192-social-bon-papier" in only:
            subprocess.run(["pdftoppm", "-r", "110", "-png", "-singlefile", pdf,
                            OUT / "192-social-bon-papier"], check=True)  # fmt: skip
            fini("192-social-bon-papier")
        texte = subprocess.run(["pdftotext", pdf, "-"], capture_output=True, text=True).stdout
        page.keyboard.press("Escape")
        page.locator("[data-test=bon-fiche]").wait_for(state="detached")
        page.locator("[data-test=bons-verifier]").click()
        code = re.search(r"[2-9A-Z]{4}-[2-9A-Z]{4}", texte).group()
        page.locator("[data-test=verifier-code]").fill(code)
        page.locator("[data-test=verifier-envoyer]").click()
        page.locator("[data-test=verifier-trouve]").wait_for()
        shot(page, "191-social-bon-verifier")
        page.keyboard.press("Escape")
        logout(page)
        login(page, "demo.direction")

    # The invoices (roadmap 7.6 on), on the data of create_demo_factures. Nothing is saved.
    factures = {"194-social-factures", "195-social-facture", "196-social-facture-ligne",
                "197-social-controle", "198-social-decision", "199-social-facture-validee"}  # fmt: skip
    if factures & only:
        logout(page)
        login(page, "demo.social")
        page.goto(f"{BASE}/social")
        page.locator("[data-test=tab-factures]").click()
        page.locator("[data-test=factures-texte]").fill("HDF")
        page.wait_for_timeout(800)
        page.locator("[data-test=facture]").first.wait_for()
        shot(page, "194-social-factures")
        page.locator("tr", has_text="-118").locator("[data-test=facture]").click()
        page.locator("[data-test=ligne-corriger]").first.wait_for()
        shot(page, "195-social-facture")
        page.locator("[data-test=ligne-corriger]").nth(3).click()
        page.locator("[data-test=ligne-calcul]").wait_for()
        shot(page, "196-social-facture-ligne")
        page.keyboard.press("Escape")
        page.locator("[data-test=ligne-dialog]").wait_for(state="detached")
        page.locator("[data-test=facture-vue]").get_by_text("Contrôle").click()
        page.locator("[data-test=controle]").wait_for()
        shot(page, "197-social-controle")
        page.locator("[data-test=controle-decider]").first.click()
        page.locator("[data-test=decision-motif]").fill("Prix convenu avec l'hôpital par courrier")
        shot(page, "198-social-decision")
        page.keyboard.press("Escape")
        page.locator("[data-test=decision-dialog]").wait_for(state="detached")
        page.locator("[data-test=facture-retour]").click()
        page.locator("tr", has_text="-119").locator("[data-test=facture]").click()
        page.locator("[data-test=lignes]").wait_for()
        shot(page, "199-social-facture-validee")
        logout(page)
        login(page, "demo.direction")

    # The medical consumption (roadmap 7.9), once an invoice is validated.
    if "200-social-consommation" in only:
        page.goto(f"{BASE}/social")
        page.locator("[data-test=tab-consommation]").click()
        page.locator("[data-test=consommation-ouvrir]").first.wait_for()
        shot(page, "200-social-consommation")

    # The exclusions and the shares (roadmap 7.10), on the data of create_demo_exclusions. Nothing saved.
    if {"201-social-exclusions", "202-social-exclusion-nouvelle"} & only:
        logout(page)
        login(page, "demo.social")
        page.goto(f"{BASE}/social")
        page.locator("[data-test=tab-exclusions]").click()
        page.locator("[data-test=exclusion-statut]").first.wait_for()
        shot(page, "201-social-exclusions")
        page.locator("[data-test=exclusions-nouvelle]").click()
        page.locator("#exclusion-agent").press_sequentially("0001", delay=40)
        page.locator(".p-autocomplete-option").first.click()
        page.locator("[data-test=exclusion-qui]:not(.p-disabled)").click()
        page.locator(".p-select-option").nth(1).click()
        page.locator("[data-test=exclusion-motif]").fill("Bon prêté à une autre personne")
        shot(page, "202-social-exclusion-nouvelle")
        logout(page)
        login(page, "demo.direction")
    if "203-paie-quotes-parts" in only:
        logout(page)
        login(page, "demo.remuneration")
        page.goto(f"{BASE}/paie")
        page.locator("[data-test=tab-elements]").click()
        page.locator("[data-test=elements-quotes]").click()
        page.locator("[data-test=quotes-rubrique]").click()
        page.locator(".p-select-option", has_text="Quote-part").click()
        shot(page, "203-paie-quotes-parts")
        logout(page)
        login(page, "demo.direction")

    # The training catalogue (roadmap 8.1), on the data of create_demo_formations. Nothing is saved.
    if {"204-formation-catalogue", "205-formation-nouvelle", "206-formation-organismes"} & only:
        logout(page)
        login(page, "demo.formation")
        page.goto(f"{BASE}/formation")
        page.locator("[data-test=tab-catalogue]").click()
        page.locator("[data-test=formation-corriger]").first.wait_for()
        shot(page, "204-formation-catalogue")
        page.locator("[data-test=formations-ajouter]").click()
        page.locator("#formation-intitule").fill("Gestion de projet")
        page.locator("#formation-domaine").press_sequentially("vie", delay=40)
        page.locator(".p-autocomplete-option").first.click()
        page.locator("#formation-duree").fill("35")
        page.locator("#formation-competences").fill("Planifier un projet et suivre son budget")
        shot(page, "205-formation-nouvelle")
        page.keyboard.press("Escape")
        page.locator("[data-test=formation-dialog]").wait_for(state="detached")
        page.locator("[data-test=tab-organismes]").click()
        page.locator("[data-test=organisme-corriger]").first.wait_for()
        shot(page, "206-formation-organismes")
        logout(page)
        login(page, "demo.direction")

    # The training sessions (roadmap 8.2), on the data of create_demo_sessions. Nothing is saved.
    if {
        "207-formation-sessions",
        "208-formation-session-nouvelle",
        "209-formation-participants",
    } & only:
        logout(page)
        login(page, "demo.formation")
        page.goto(f"{BASE}/formation")
        page.locator("[data-test=session]").first.wait_for()
        shot(page, "207-formation-sessions")
        page.locator("[data-test=sessions-ajouter]").click()
        for liste, choix in (("formation", "Anglais"), ("organisme", "Savoirs")):
            page.locator(f"[data-test=session-{liste}]").click()
            page.locator(".p-select-option").filter(has_text=choix).first.click()
        shot(page, "208-formation-session-nouvelle")
        page.locator("[data-test=session-dialog]").get_by_role("button", name="Annuler").click()
        page.locator("[data-test=session-dialog]").wait_for(state="detached")
        page.locator("[data-test=session]").filter(has_text="Sécurité").first.click()
        page.locator("[data-test=participant-statut]").first.wait_for()
        shot(page, "209-formation-participants")
        logout(page)
        login(page, "demo.direction")

    # The training results (roadmap 8.3), on the results of create_demo_sessions. Nothing is saved.
    if {"210-formation-resultats", "211-fiche-formations"} & only:
        logout(page)
        login(page, "demo.formation")
        page.goto(f"{BASE}/formation")
        page.locator("[data-test=session]").filter(has_text="Excel").first.click()
        page.locator("[data-test=session-resultats]").click()
        page.locator("[data-test=resultat-ligne]").first.wait_for()
        shot(page, "210-formation-resultats")
        page.locator("[data-test=resultats-dialog]").get_by_role("button", name="Annuler").click()
        page.locator("[data-test=resultats-dialog]").wait_for(state="detached")
        page.locator("[data-test=participants] a").first.click()
        page.locator("[data-test=formation-suivie]").first.wait_for()
        carte = page.locator("[data-test=fiche-formations]")
        carte.scroll_into_view_if_needed()
        shot(page, "211-fiche-formations")
        logout(page)
        login(page, "demo.direction")

    # The agents in training (roadmap 8.4), on the session of create_demo_sessions that is running.
    if {"212-absences-formation"} & only:
        logout(page)
        login(page, "demo.personnel")
        page.goto(f"{BASE}/agents/absences")
        page.locator("[data-test=absences-vue] button").nth(1).click()
        page.locator("[data-test=en-formation]").wait_for()
        shot(page, "212-absences-formation")
        logout(page)
        login(page, "demo.direction")

    # The needs and the plan (roadmap 8.5), on create_demo_sessions. A revision is left in
    # preparation.
    if {"213-formation-besoins", "214-formation-plan-preparation", "215-formation-plan"} & only:
        logout(page)
        login(page, "demo.formation")
        page.goto(f"{BASE}/formation")
        page.locator("[data-test=tab-besoins]").click()
        page.locator("[data-test=besoin-etat]").first.wait_for()
        shot(page, "213-formation-besoins")
        page.locator("[data-test=tab-plan]").click()
        page.locator("[data-test=plan-chiffres]").wait_for()
        shot(page, "215-formation-plan")
        page.locator("[data-test=plan-preparer]").click()
        page.locator("[data-test=plan-ligne]").first.wait_for()
        shot(page, "214-formation-plan-preparation")
        logout(page)
        login(page, "demo.direction")

    # The training statistics (roadmap 8.6).
    if {"216-formation-statistiques"} & only:
        page.goto(f"{BASE}/formation")
        page.locator("[data-test=tab-statistiques]").click()
        page.locator("[data-test=stats-chiffres]").wait_for()
        shot(page, "216-formation-statistiques")

    # The documents issued and their templates (roadmap 9.1). Nothing is issued.
    if {"217-editer-document", "218-modeles-documents"} & only:
        logout(page)
        login(page, "demo.carriere")
        page.goto(f"{BASE}/agents/5")
        page.locator("[data-test=edition-nouvelle]").click()
        page.locator("[data-test=editer-modele]").click()
        page.get_by_role("option", name="Attestation de service").click()
        page.locator("[data-test=texte-corps]").wait_for()
        shot(page, "217-editer-document")
        page.goto(f"{BASE}/referentiels")
        page.locator("[data-test=tab-modeles]").click()
        page.locator("[data-test=modele-corriger]").first.wait_for()
        shot(page, "218-modeles-documents")
        logout(page)
        login(page, "demo.direction")

    # The list builder (roadmap 9.2).
    if {"219-listes"} & only:
        page.goto(f"{BASE}/listes")
        page.locator("[data-test=liste-apercu]").wait_for()
        shot(page, "219-listes")

    # The backups (roadmap 9.5), against a backend whose SYRH_SAUVEGARDE_DOSSIER has a backup and a test.
    if {"223-sauvegardes"} & only:
        logout(page)
        login(page, "demo.admin")
        page.goto(f"{BASE}/systeme")
        page.locator("[data-test=sauvegardes] dl").wait_for()
        shot(page, "223-sauvegardes")
        logout(page)
        login(page, "demo.direction")

    # The accounts in Django admin, for the manual of the administrators (roadmap 9.7).
    if {"224-admin-utilisateurs"} & only:
        logout(page)
        login(page, "demo.admin")
        page.goto(BASE + "/admin/accounts/user/")
        page.locator("input.action-select").first.wait_for()
        shot(page, "224-admin-utilisateurs")
        logout(page)
        login(page, "demo.direction")

    # The parallel run (roadmap 6.18), on the data of create_demo_double. Nothing is submitted. 176 and
    # 177 need this month imported, SYRH_OFFICIEL being a file with errors for 175; 178 needs every
    # difference of the closed months explained.
    double = {
        "174-paie-double", "175-paie-double-erreurs", "176-paie-double-comparaison",
        "177-paie-double-expliquer", "178-paie-double-bascule",
    }  # fmt: skip
    if double & only:
        logout(page)
        login(page, "demo.remuneration")
        page.goto(f"{BASE}/paie?onglet=double")
        page.locator("[data-test=double-mois]").wait_for()
        tall(page, "174-paie-double")
        if "175-paie-double-erreurs" in only:
            page.locator("[data-test=double-importer]").last.click()
            page.set_input_files("[data-test=officiel-fichier]", os.environ["SYRH_OFFICIEL"])
            page.locator("[data-test=officiel-importer]").click()
            page.locator("[data-test=officiel-erreurs]").wait_for()
            shot(page, "175-paie-double-erreurs")
            page.keyboard.press("Escape")
        if {"176-paie-double-comparaison", "177-paie-double-expliquer"} & only:
            page.locator("[data-test=double-comparer]").last.click()
            page.locator("[data-test=comparaison]").wait_for()
            page.locator("[data-test=double-titre]").scroll_into_view_if_needed()
            page.evaluate(
                "document.querySelector('[data-test=double-titre]').scrollIntoView({block: 'start'})"
            )
            shot(page, "176-paie-double-comparaison")
            page.locator("[data-test=comparaison-poste]").nth(1).click()
            page.locator("[data-test=comparaison-ecarts] thead input[type=checkbox]").check()
            page.locator("[data-test=comparaison-expliquer-ensemble]").click()
            page.locator("[data-test=explication-dialog]").wait_for()
            shot(page, "177-paie-double-expliquer")
            page.keyboard.press("Escape")
        if "178-paie-double-bascule" in only:
            page.locator("[data-test=double-soumettre]").click()
            page.locator("[data-test=double-dialog]").wait_for()
            shot(page, "178-paie-double-bascule")
            page.keyboard.press("Escape")
        logout(page)
        login(page, "demo.direction")

    # 137 needs the month's statement not validated, 130 needs it validated and every agent
    # completed (Mulongo has no grade): the demo data only allow the first, so 130 is skipped until
    # both are done by hand. 149 needs the same, before the anomaly is justified; 130 comes after.
    cloture = {"130-paie-soumettre-cloture", "137-paie-cloture-releve", "149-paie-cloture-anomalie"}
    if not only or cloture & only:
        logout(page)
        login(page, "demo.remuneration")
        page.goto(f"{BASE}/paie")
        page.locator("[data-test=periode-detail]").wait_for()
        page.wait_for_load_state("networkidle")
        if page.locator("[data-test=periode-lien-releve]").count():
            shot(page, "137-paie-cloture-releve")
        else:
            page.locator("[data-test=periode-soumettre]").click()
            page.locator("[data-test=chiffres-mois]").last.wait_for()
            page.locator("[data-test=periode-comparaison]").wait_for(state="detached")
            anomalie = page.locator("[data-test=periode-a-justifier]").count()
            shot(page, "149-paie-cloture-anomalie" if anomalie else "130-paie-soumettre-cloture")
            page.keyboard.press("Escape")
        logout(page)
        login(page, "demo.direction")

    # The school bonus is set on the month in progress for its two pictures, then taken off.
    if not only or {"134-paie-calcul-famille", "135-paie-prime-scolarite"} & set(only):
        logout(page)
        login(page, "demo.remuneration")
        choisir = page.locator("[data-test=periode-choisir-scolarite]")
        dialogue = page.locator("[data-test=periode-dialog]")
        page.goto(f"{BASE}/paie")
        choisir.click()
        dialogue.wait_for()
        shot(page, "135-paie-prime-scolarite")
        page.locator("[data-test=periode-confirmer]").click()
        dialogue.wait_for(state="detached")
        page.locator("[data-test=tab-calcul]").click()
        row = page.locator("[data-test=calcul] tbody tr", has_text="Mbala")
        row.locator("[data-test=calcul-voir]").click()
        page.locator("[data-test=calcul-periode]").first.wait_for()
        shot(page, "134-paie-calcul-famille")
        page.goto(f"{BASE}/paie")
        choisir.click()
        page.locator("[data-test=periode-confirmer]").click()
        dialogue.wait_for(state="detached")
        logout(page)
        login(page, "demo.direction")

    page.goto(f"{BASE}/carriere")
    page.wait_for_load_state("networkidle")
    shot(page, "06-module-upcoming")

    # --- Agent list ----------------------------------------------------------
    page.goto(f"{BASE}/agents")
    page.locator("[data-test=agents] tbody tr").first.wait_for()
    page.wait_for_load_state("networkidle")
    shot(page, "31-agents")
    page.locator("[data-test=agents-unite]").click()
    page.get_by_role("treeitem", name="DT — Direction technique").locator(".p-tree-node-label").click()
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(500)
    shot(page, "32-agents-service")
    page.goto(f"{BASE}/agents?statut=tous&date=2018-01-01")
    page.locator("[data-test=agents] tbody tr").first.wait_for()
    page.wait_for_load_state("networkidle")
    page.locator("[data-test=agents-statut]").click()
    page.wait_for_timeout(400)
    shot(page, "33-agents-statuts")
    page.keyboard.press("Escape")

    # --- Agent summary (Direction RH opens Paie, so the bank account shows) ----
    page.goto(f"{BASE}/agents/8")
    page.locator("[data-test=fiche-chronologie]").wait_for()
    page.wait_for_load_state("networkidle")
    shot(page, "40-fiche")
    timeline = page.locator("[data-test=fiche-chronologie]")
    timeline.scroll_into_view_if_needed()
    box = timeline.bounding_box()
    viewport = page.viewport_size
    top = max(box["y"] - 20, 0)
    shot(page, "41-fiche-chronologie", clip={"x": 0, "y": top, "width": viewport["width"],
                                             "height": min(box["height"] + 40, viewport["height"] - top)})  # fmt: skip

    # Dark theme
    page.goto(f"{BASE}/")
    page.wait_for_load_state("networkidle")
    page.get_by_role("radio", name="Thème sombre").first.click()
    shot(page, "07-dark-theme")
    page.get_by_role("radio", name="Thème clair").first.click()

    # --- Référentiels --------------------------------------------------------
    page.goto(f"{BASE}/referentiels")
    page.locator("[data-test=tree]").wait_for()
    page.wait_for_load_state("networkidle")
    page.locator("[data-test=expand-all]").click()
    tall(page, "08-organisation")

    page.locator("[data-test=search]").fill("formation")
    page.wait_for_timeout(500)
    shot(page, "09-organisation-search")
    page.locator("[data-test=search]").fill("")

    page.locator("[data-test=date] input").click()
    page.locator(".p-datepicker-panel").wait_for()
    shot(page, "10-organisation-date-picker")
    page.keyboard.press("Escape")
    store_set(page, "referentiels", "s.date = new Date(2024, 5, 1)")
    page.wait_for_load_state("networkidle")
    page.locator("[data-test=expand-all]").click()
    tall(page, "11-organisation-2024")

    page.locator("[data-test=tab-sites]").click()
    page.locator("[data-test=sites]").wait_for()
    page.wait_for_load_state("networkidle")
    page.locator("[data-test=closed-sites]").click()
    page.wait_for_load_state("networkidle")
    shot(page, "12-sites")

    page.locator("[data-test=tab-classification]").click()
    page.locator("[data-test=classification] tbody tr", has_text="Cadres de direction").wait_for()
    page.wait_for_load_state("networkidle")
    page.locator("[data-test=classification-expand-all]").click()
    page.locator("[data-test=classification] tbody tr", has_text="Échelon 1").first.wait_for()
    page.locator("[data-test=classification-collapse-all]").click()
    grid_row(page, "Cadres de collaboration").locator("button").first.click()
    grid_row(page, "Attaché de 2e classe").locator("button").first.click()
    shot(page, "13-classification")

    store_set(page, "referentiels", "s.classification.date = new Date(2024, 5, 1)")
    page.wait_for_load_state("networkidle")
    grid_row(page, "Attaché de 2e classe").wait_for()
    grid_row(page, "Attaché de 2e classe").locator("button").first.click()
    shot(page, "14-classification-2024")

    page.locator("[data-test=tab-fonctions]").click()
    page.locator("[data-test=fonctions] tbody tr", has_text="Chef de service").wait_for()
    page.wait_for_load_state("networkidle")
    tall(page, "14b-fonctions")

    page.locator("[data-test=fonctions-search]").fill("chef")
    page.wait_for_timeout(400)
    shot(page, "14c-fonctions-search")
    page.locator("[data-test=fonctions-search]").fill("")

    store_set(page, "referentiels", "s.fonctions.date = new Date(2023, 11, 31)")
    page.wait_for_load_state("networkidle")
    page.locator("[data-test=fonctions] tbody tr", has_text="Chargé d'études").wait_for()
    page.locator("[data-test=fonctions-search]").fill("etudes")
    page.wait_for_timeout(400)
    shot(page, "14d-fonctions-2023")
    page.locator("[data-test=fonctions-search]").fill("")

    page.locator("[data-test=tab-types-contrat]").click()
    page.locator("[data-test=types-contrat] tbody tr", has_text="Stage").wait_for()
    page.wait_for_load_state("networkidle")
    shot(page, "14e-types-contrat")

    store_set(page, "referentiels", "s.typesContrat.date = new Date(2022, 5, 1)")
    page.wait_for_load_state("networkidle")
    page.locator("[data-test=types-contrat] tbody tr", has_text="apprentissage").wait_for()
    shot(page, "14f-types-contrat-2022")

    page.locator("[data-test=tab-pieces]").click()
    page.locator("[data-test=pieces] tbody tr", has_text="Sortie").wait_for()
    page.wait_for_load_state("networkidle")
    store_set(page, "referentiels", "s.pieces.expanded = {'ev-engagement': true}")
    page.locator("[data-test=pieces] tbody tr", has_text="Contrat signé").wait_for()
    tall(page, "14g-pieces")

    page.locator("[data-test=pieces-search]").fill("decision")
    page.wait_for_timeout(400)
    tall(page, "14h-pieces-decision")
    page.locator("[data-test=pieces-search]").fill("")

    store_set(page, "referentiels", "s.pieces.date = new Date(2023, 5, 1)")
    page.wait_for_load_state("networkidle")
    page.locator("[data-test=pieces-search]").fill("engagement")
    page.locator("[data-test=pieces] tbody tr", has_text="casier").wait_for()
    shot(page, "14i-pieces-2023")
    page.locator("[data-test=pieces-search]").fill("")

    page.locator("[data-test=tab-sorties]").click()
    page.locator("[data-test=suspensions] tbody tr", has_text="Détachement").wait_for()
    page.locator("[data-test=motifs] tbody tr", has_text="Démission").wait_for()
    page.wait_for_load_state("networkidle")
    tall(page, "14j-sorties")

    page.locator("[data-test=sorties-search]").fill("decision")
    page.wait_for_timeout(400)
    tall(page, "14k-sorties-decision")
    page.locator("[data-test=sorties-search]").fill("")

    page.locator("[data-test=tab-banques]").click()
    page.locator("[data-test=banques] tbody tr", has_text="Trésor").wait_for()
    page.wait_for_load_state("networkidle")
    shot(page, "14l-banques")

    store_set(page, "referentiels", "s.banques.date = new Date(2021, 11, 31)")
    page.wait_for_load_state("networkidle")
    page.locator("[data-test=banques] tbody tr", has_text="Union des Banques").wait_for()
    shot(page, "14m-banques-2021")
    store_set(page, "referentiels", "s.banques.date = new Date()")

    page.locator("[data-test=tab-parametres]").click()
    page.locator("[data-test=parametres] tbody tr", has_text="30 ans").wait_for()
    page.wait_for_load_state("networkidle")
    shot(page, "14n-parametres")

    store_set(page, "referentiels", "s.parametres.date = new Date(2019, 5, 1)")
    page.wait_for_load_state("networkidle")
    page.locator("[data-test=parametres] tbody tr", has_text="4 enfants").wait_for()
    shot(page, "14o-parametres-2019")
    store_set(page, "referentiels", "s.parametres.date = new Date()")

    # --- Editing the reference data (Gestion de carrière) ----------------------
    if not only or only & {"14p-edition-ajouter", "14q-edition-erreur", "14r-edition-menu",
                           "14s-edition-remplacer", "14t-organisation-sous-unite",
                           "14u-organisation-apercu", "14v-types-piece"}:  # fmt: skip
        logout(page)
        login(page, "demo.carriere")
        page.goto(f"{BASE}/referentiels")
        page.locator("[data-test=tab-fonctions]").click()
        page.locator("[data-test=fonctions] tbody tr", has_text="Juriste").wait_for()
        page.wait_for_load_state("networkidle")

        page.locator("[data-test=fonctions-ajouter]").click()
        dialog = page.locator("[data-test=edition-dialog]")
        dialog.wait_for()
        page.fill("#champ-code", "AUD")
        page.fill("#champ-nom", "Auditeur interne")
        shot(page, "14p-edition-ajouter")

        page.fill("#champ-code", "CS")  # already used: the server refuses, nothing is saved
        page.locator("[data-test=edition-enregistrer]").click()
        page.locator("[data-test=edition-erreur]").wait_for()
        shot(page, "14q-edition-erreur")
        page.locator("[data-test=edition-annuler]").click()
        dialog.wait_for(state="hidden")

        row = page.locator("[data-test=fonctions] tbody tr", has_text="Juriste").first
        row.locator("[data-test=ligne-actions]").click()
        page.locator("[data-test=ligne-menu]").wait_for()
        shot(page, "14r-edition-menu")
        page.get_by_role("menuitem", name="Remplacer à une date").click()
        dialog.wait_for()
        shot(page, "14s-edition-remplacer")
        page.locator("[data-test=edition-annuler]").click()
        dialog.wait_for(state="hidden")

        # Trees (phase 1.10): add under a unit, the preview of a replacement, document types.
        page.locator("[data-test=tab-organisation]").click()
        page.locator("[data-test=expand-all]").click()
        dt = page.locator("[data-test=tree] tbody tr", has_text="Direction technique").first
        dt.wait_for()
        dt.locator("[data-test=ajouter-sous]").click()
        dialog.wait_for()
        page.fill("#champ-code", "DT-NUM")
        page.fill("#champ-nom", "Département du numérique")
        shot(page, "14t-organisation-sous-unite")
        page.locator("[data-test=edition-annuler]").click()
        dialog.wait_for(state="hidden")

        dt.locator("[data-test=ligne-actions]").click()
        page.get_by_role("menuitem", name="Remplacer à une date").click()
        dialog.wait_for()
        page.fill("#champ-date_effet", "01/01/2028")
        page.keyboard.press("Tab")
        page.locator("[data-test=edition-apercu]").wait_for()
        page.wait_for_load_state("networkidle")
        shot(page, "14u-organisation-apercu")
        page.locator("[data-test=edition-annuler]").click()
        dialog.wait_for(state="hidden")

        page.locator("[data-test=tab-pieces]").click()
        page.locator("[data-test=types-document] tbody tr", has_text="Décision").first.wait_for()
        page.wait_for_load_state("networkidle")
        page.locator("[data-test=types-document]").scroll_into_view_if_needed()
        shot(page, "14v-types-piece")
        logout(page)
        login(page, "demo.direction")

    # --- Agents' documents (Gestion de carrière, then Social) ---------------
    logout(page)
    login(page, "demo.carriere")
    page.goto(f"{BASE}/agents/pieces")
    page.locator("#agent-picker").fill("0005")
    page.get_by_role("option").first.click()
    page.locator("[data-test=documents] tbody tr").first.wait_for()
    page.wait_for_load_state("networkidle")
    shot(page, "22-pieces-agent")
    page.locator("[data-test=documents-retires] input").click()
    page.wait_for_load_state("networkidle")
    page.locator("[data-test=documents-motif]").wait_for()
    shot(page, "23-pieces-retirees")
    page.locator("[data-test=documents-retires] input").click()
    page.locator("[data-test=documents-ajouter]").click()
    page.locator("[data-test=ajout-dialog]").wait_for()
    page.locator("[data-test=ajout-fichier]").set_input_files(
        files=[{"name": "Lettre.docx", "mimeType": "application/octet-stream", "buffer": b"x"}]
    )
    shot(page, "24-pieces-ajouter")
    page.keyboard.press("Escape")
    page.locator("[data-test=documents-retirer]").first.click()
    page.locator("[data-test=retrait-dialog]").wait_for()
    page.locator("[data-test=retrait-motif]").fill("Déposée sur le mauvais agent")
    shot(page, "25-pieces-retirer")
    page.keyboard.press("Escape")
    logout(page)
    login(page, "demo.social")
    page.goto(f"{BASE}/agents/pieces")
    page.locator("#agent-picker").fill("0002/2008")
    page.get_by_role("option").first.click()
    page.locator("[data-test=documents] tbody tr").first.wait_for()
    page.wait_for_load_state("networkidle")
    shot(page, "26-pieces-confidentielle")

    # --- Events and their required pieces (documents on events) -------------
    def pick(matricule: str) -> None:
        page.goto(f"{BASE}/agents/pieces")
        page.locator("#agent-picker").fill(matricule)
        page.get_by_role("option").first.click()
        page.locator("[data-test=evenement]").first.wait_for()
        page.wait_for_load_state("networkidle")

    def section(name: str) -> None:
        card = page.locator("[data-test=evenements]")
        card.scroll_into_view_if_needed()
        box = card.bounding_box()
        viewport = page.viewport_size
        clip = {"x": 0, "y": max(box["y"] - 20, 0), "width": viewport["width"],
                "height": min(box["height"] + 40, viewport["height"] - max(box["y"] - 20, 0))}
        shot(page, name, clip=clip)

    logout(page)
    login(page, "demo.carriere")
    pick("0002/2008")
    section("27-evenements")
    page.locator("[data-test=piece-joindre]").first.click()
    page.locator("[data-test=joindre-dialog]").wait_for()
    page.wait_for_load_state("networkidle")
    shot(page, "28-evenements-joindre")
    page.keyboard.press("Escape")
    pick("0005/2012")
    section("29-evenements-mutation")
    logout(page)
    login(page, "demo.formation")
    pick("0001/2008")
    section("30-evenements-confidentielle")

    # --- Hiring an agent (creates one: take these against the scratch servers) --
    if not only or only & {"34-engager-identite", "35-engager-contrat", "36-engager-poste",
                           "37-engager-recap", "38-engager-erreur", "39-engager-pieces"}:
        logout(page)
        login(page, "demo.carriere")
        page.goto(f"{BASE}/agents")
        page.locator("[data-test=agents-nouveau]").click()
        page.locator("[data-test=etape-identite]").wait_for()
        page.locator("[data-test=f-nom]").fill("Mukendi")
        page.locator("[data-test=f-postnom]").fill("Kalonji")
        page.locator("[data-test=f-prenom]").fill("Patrick")
        page.get_by_text("Masculin", exact=True).click()
        page.locator("[data-test=f-naissance] input").fill("18/04/1972")
        page.keyboard.press("Escape")
        page.locator("[data-test=f-lieu]").fill("Kananga")
        shot(page, "34-engager-identite")
        page.locator("[data-test=suivant]").click()
        page.locator("[data-test=suivant]").click()
        page.locator("[data-test=f-debut] input").fill("05/01/2026")
        page.keyboard.press("Escape")
        page.locator("[data-test=f-type]").click()
        page.get_by_role("option", name="Contrat à durée déterminée").click()
        page.locator("[data-test=f-fin] input").fill("04/01/2027")
        page.keyboard.press("Escape")
        page.wait_for_load_state("networkidle")
        shot(page, "35-engager-contrat")
        page.locator("[data-test=suivant]").click()
        page.locator("[data-test=f-unite]").click()
        page.get_by_role("treeitem", name="DRH — Direction des Ressources humaines").locator(
            ".p-tree-node-label").click()  # fmt: skip
        page.locator("[data-test=f-fonction]").click()
        page.get_by_role("option", name="Juriste").first.click()
        page.locator("[data-test=f-grade]").click()
        page.get_by_role("option").nth(2).click()
        page.locator("[data-test=f-echelon]").click()
        page.get_by_role("option").first.click()
        shot(page, "36-engager-poste")
        page.locator("[data-test=suivant]").click()
        page.locator("[data-test=resume]").wait_for()
        page.wait_for_load_state("networkidle")
        tall(page, "37-engager-recap")
        # A matricule already taken: the form goes back to Identité, the error under the field.
        page.locator("[data-test=autre-agent]").click()
        page.locator("[data-test=precedent]").click()
        page.locator("[data-test=precedent]").click()
        page.locator("[data-test=precedent]").click()
        page.locator("[data-test=precedent]").click()
        suggested = page.locator("[data-test=f-matricule]").input_value()
        page.locator("[data-test=f-matricule]").fill("ARPTC/0001/2008")
        for _ in range(4):
            page.locator("[data-test=suivant]").click()
        page.locator("[data-test=autre-agent]").click()
        page.locator("[data-test=enregistrer]").click()
        page.locator("[data-test=etape-identite] .error").first.wait_for()
        shot(page, "38-engager-erreur")
        page.locator("[data-test=f-matricule]").fill(suggested)
        for _ in range(4):
            page.locator("[data-test=suivant]").click()
        page.locator("[data-test=autre-agent]").click()
        page.locator("[data-test=enregistrer]").click()
        page.locator("[data-test=evenement]").first.wait_for()
        page.wait_for_load_state("networkidle")
        page.locator("[data-test=evenements]").scroll_into_view_if_needed()
        shot(page, "39-engager-pieces")
        logout(page)
        login(page, "demo.social")

    # --- Validation workflow (creates entries: take these against the scratch servers) --
    VALIDATION_SHOTS = {"42-fonctions-niveaux", "43-circuits-validation", "44-fiche-brouillon",
                        "45-validations-a-valider", "46-validations-rejet", "47-mes-saisies",
                        "48-validations-suivi", "49-validations-approuver"}  # fmt: skip

    def api(method: str, path: str, **kw):
        """Call the API with the page's session, as the screens do."""
        token = next((c["value"] for c in ctx.cookies() if c["name"] == "csrftoken"), "")
        if not token:
            page.request.get(f"{BASE}/api/auth/csrf/")
            token = next(c["value"] for c in ctx.cookies() if c["name"] == "csrftoken")
        response = page.request.fetch(f"{BASE}{path}", method=method,
                                      headers={"X-CSRFToken": token, "Referer": BASE}, **kw)  # fmt: skip
        assert response.ok, (path, response.status, response.text())
        return response.json()

    def one(rows, **match):
        return next(r for r in rows if all(r.get(k) == v for k, v in match.items()))

    if not only or only & VALIDATION_SHOTS:
        logout(page)
        login(page, "demo.direction")
        page.goto(f"{BASE}/referentiels")
        page.locator("[data-test=tab-fonctions]").click()
        page.locator("[data-test=fonctions] tbody tr").first.wait_for()
        page.wait_for_load_state("networkidle")
        shot(page, "42-fonctions-niveaux")
        page.locator("[data-test=tab-validations]").click()
        page.locator("[data-test=regles] tbody tr").first.wait_for()
        page.wait_for_load_state("networkidle")
        shot(page, "43-circuits-validation")

        # The attaché hires an agent and attaches every mandatory piece, through the API.
        logout(page)
        login(page, "demo.carriere")
        today = date.today().isoformat()
        unites = api("GET", "/api/referentiels/unites/")
        fonctions = api("GET", "/api/referentiels/fonctions/")
        types = api("GET", "/api/referentiels/types-contrat/")
        grades = api("GET", "/api/referentiels/grades/")
        attache = one(grades, code="AT2")["id"]
        echelons = [e for e in api("GET", "/api/referentiels/echelons/") if e["grade"] == attache]
        matricule = api("GET", f"/api/agents/matricule-suivant/?annee={today[:4]}")["matricule"]
        agent = api("POST", "/api/agents/", data={
            "matricule": matricule, "nom": "Lunda", "postnom": "Mwamba", "prenom": "Sarah",
            "sexe": "F", "date_naissance": "1996-05-14", "lieu_naissance": "Kinshasa",
            "contrat": {"type_contrat": one(types, code="CDI")["id"], "date_debut": today},
            "affectation": {"unite": one(unites, code="DRH-CAR-GES")["id"],
                            "fonction": one(fonctions, code="ATB")["id"]},
            "classement": {"echelon": echelons[0]["id"]},
        })  # fmt: skip
        evenements = api("GET", f"/api/agents/{agent['id']}/evenements/")
        engagement = one(evenements, evenement="engagement")
        types_document = api("GET", "/api/referentiels/types-document/")
        for piece in engagement["pieces"]:
            if not piece["obligatoire"]:
                continue
            document = api("POST", f"/api/agents/{agent['id']}/documents/", multipart={
                "type_document": str(one(types_document, code=piece["code"])["id"]),
                "fichier": {"name": f"{piece['code']} Lunda.pdf", "mimeType": "application/pdf",
                            "buffer": b"%PDF-1.4 demo " + piece["code"].encode()},
            })  # fmt: skip
            api("POST", f"/api/agents/{agent['id']}/evenements/contrat/{engagement['id']}/pieces/",
                data={"document": document["id"]})  # fmt: skip
        page.goto(f"{BASE}/agents/{agent['id']}")
        page.locator("[data-test=fiche-etape-soumettre]").wait_for()
        page.wait_for_load_state("networkidle")
        shot(page, "44-fiche-brouillon")
        page.locator("[data-test=fiche-etape-soumettre]").click()
        page.locator("[data-test=fiche-etape-validation]", has_text="Soumise").wait_for()

        # The chef de bureau rejects it with a reason.
        logout(page)
        login(page, "demo.chef-bureau-carriere")
        page.goto(f"{BASE}/validations")
        page.locator("[data-test=validation-ligne]").first.wait_for()
        page.wait_for_load_state("networkidle")
        shot(page, "45-validations-a-valider")
        page.locator("[data-test=action-rejeter]").first.click()
        page.locator("[data-test=rejet-motif]").fill(
            "Le diplôme joint n'est pas certifié conforme : joignez la copie certifiée."
        )
        shot(page, "46-validations-rejet")
        page.locator("[data-test=rejet-confirmer]").click()
        page.locator("[data-test=validations-vide]").wait_for()

        # The attaché finds the reason in Mes saisies and submits again.
        logout(page)
        login(page, "demo.carriere")
        page.goto(f"{BASE}/validations")
        page.locator("[data-test=tab-mes-saisies]").click()
        page.locator("[data-test=validation-motif]").first.wait_for()
        page.wait_for_load_state("networkidle")
        shot(page, "47-mes-saisies")
        page.locator("[data-test=action-soumettre]").first.click()
        page.locator("[data-test=validation-statut]", has_text="Soumise").first.wait_for()

        # The chef de bureau validates; the Engagement goes to the directeur.
        logout(page)
        login(page, "demo.chef-bureau-carriere")
        page.goto(f"{BASE}/validations")
        page.locator("[data-test=action-valider]").first.click()
        page.locator("[data-test=validation-confirmer]").click()
        page.locator("[data-test=validations-vide]").wait_for()

        logout(page)
        login(page, "demo.direction")
        page.goto(f"{BASE}/validations")
        page.locator("[data-test=tab-suivi]").click()
        page.locator("[data-test=validation-ligne]").first.wait_for()
        page.wait_for_load_state("networkidle")
        shot(page, "48-validations-suivi")
        page.locator("[data-test=tab-a-valider]").click()
        page.locator("[data-test=action-valider]").first.click()
        page.locator("[data-test=validation-dialog]").wait_for()
        shot(page, "49-validations-approuver")
        page.locator("[data-test=validation-confirmer]").click()
        page.locator("[data-test=validations-vide]").wait_for()

    # --- The wife (creates one: take these against the scratch servers) --------
    CONJOINT_SHOTS = {"50-fiche-dependants", "51-conjoint-ajouter", "52-conjoint-brouillon",
                      "53-conjoint-soumis"}  # fmt: skip
    if not only or only & CONJOINT_SHOTS:
        def agent_id(matricule: str) -> int:
            rows = api("GET", f"/api/agents/?q={matricule}&statut=")["results"]
            return one(rows, matricule=matricule)["id"]

        logout(page)
        login(page, "demo.personnel")
        page.goto(f"{BASE}/agents/{agent_id('ARPTC/0001/2008')}")
        page.locator("[data-test=fiche-conjoint]").wait_for()
        page.wait_for_load_state("networkidle")
        page.locator("[data-test=fiche-dependants]").scroll_into_view_if_needed()
        shot(page, "50-fiche-dependants")

        # A male agent without a wife: add her, attach the certificate, submit.
        ilunga = agent_id("ARPTC/0003/2010")
        page.goto(f"{BASE}/agents/{ilunga}")
        page.locator("[data-test=fiche-conjoint-ajouter]").click()
        page.locator("[data-test=conjoint-dialog]").wait_for()
        page.locator("[data-test=c-nom]").fill("Mujinga")
        page.locator("[data-test=c-postnom]").fill("Kabange")
        page.locator("[data-test=c-prenom]").fill("Thérèse")
        page.locator("[data-test=c-naissance] input").fill("03/02/1972")
        page.keyboard.press("Escape")
        page.locator("[data-test=c-lieu]").fill("Lubumbashi")
        page.locator("[data-test=c-mariage] input").fill("17/06/1995")
        page.keyboard.press("Escape")
        shot(page, "51-conjoint-ajouter")
        page.locator("[data-test=conjoint-enregistrer]").click()
        page.locator("[data-test=fiche-conjoint-statut]").wait_for()
        page.wait_for_load_state("networkidle")
        page.locator("[data-test=fiche-dependants]").scroll_into_view_if_needed()
        shot(page, "52-conjoint-brouillon")
        evenements = api("GET", f"/api/agents/{ilunga}/evenements/")
        mariage = one(evenements, modele="conjoint")
        types_document = api("GET", "/api/referentiels/types-document/")
        document = api("POST", f"/api/agents/{ilunga}/documents/", multipart={
            "type_document": str(one(types_document, code="AMA")["id"]),
            "fichier": {"name": "Acte de mariage Ilunga.pdf", "mimeType": "application/pdf",
                        "buffer": b"%PDF-1.4 acte de mariage Ilunga"},
        })  # fmt: skip
        api("POST", f"/api/agents/{ilunga}/evenements/conjoint/{mariage['id']}/pieces/",
            data={"document": document["id"]})  # fmt: skip
        page.reload()
        page.locator("[data-test=fiche-etape-soumettre]").first.click()
        page.locator("[data-test=fiche-conjoint-statut]", has_text="Soumise").wait_for()
        page.locator("[data-test=fiche-chronologie]").scroll_into_view_if_needed()
        shot(page, "53-conjoint-soumis")

        # The chef de service validates it.
        logout(page)
        login(page, "demo.chef-personnel")
        page.goto(f"{BASE}/validations")
        page.locator("[data-test=action-valider]").first.click()
        page.locator("[data-test=validation-confirmer]").click()
        page.locator("[data-test=validations-vide]").wait_for()

    # --- Children (creates one: take these against the scratch servers) --------
    ENFANT_SHOTS = {"54-fiche-enfants", "55-enfant-ajouter", "56-enfant-brouillon",
                    "57-enfant-soumis"}  # fmt: skip
    if not only or only & ENFANT_SHOTS:
        def agent_id(matricule: str) -> int:
            rows = api("GET", f"/api/agents/?q={matricule}&statut=")["results"]
            return one(rows, matricule=matricule)["id"]

        logout(page)
        login(page, "demo.personnel")
        page.goto(f"{BASE}/agents/{agent_id('ARPTC/0001/2008')}")
        page.locator("[data-test=fiche-enfant]").first.wait_for()
        page.wait_for_load_state("networkidle")
        page.locator("[data-test=fiche-dependants]").scroll_into_view_if_needed()
        shot(page, "54-fiche-enfants")

        # A female agent: add her child, attach the certificate, submit.
        mbuyi = agent_id("ARPTC/0004/2011")
        page.goto(f"{BASE}/agents/{mbuyi}")
        page.locator("[data-test=fiche-enfant-ajouter]").click()
        page.locator("[data-test=enfant-dialog]").wait_for()
        page.locator("[data-test=e-nom]").fill("Mbuyi")
        page.locator("[data-test=e-postnom]").fill("Kabedi")
        page.locator("[data-test=e-prenom]").fill("Naomie")
        page.locator("#enfant-sexe-F").click()
        page.locator("[data-test=e-naissance] input").fill("14/03/2019")
        page.keyboard.press("Escape")
        page.locator("[data-test=e-lieu]").fill("Kinshasa")
        shot(page, "55-enfant-ajouter")
        page.locator("[data-test=enfant-enregistrer]").click()
        page.locator("[data-test=fiche-enfant-statut]").wait_for()
        page.wait_for_load_state("networkidle")
        page.locator("[data-test=fiche-dependants]").scroll_into_view_if_needed()
        shot(page, "56-enfant-brouillon")
        evenements = api("GET", f"/api/agents/{mbuyi}/evenements/")
        naissance = one(evenements, modele="enfant")
        types_document = api("GET", "/api/referentiels/types-document/")
        document = api("POST", f"/api/agents/{mbuyi}/documents/", multipart={
            "type_document": str(one(types_document, code="ANA")["id"]),
            "fichier": {"name": "Acte de naissance Naomie Mbuyi.pdf",
                        "mimeType": "application/pdf",
                        "buffer": b"%PDF-1.4 acte de naissance Naomie Mbuyi"},
        })  # fmt: skip
        api("POST", f"/api/agents/{mbuyi}/evenements/enfant/{naissance['id']}/pieces/",
            data={"document": document["id"]})  # fmt: skip
        page.reload()
        page.locator("[data-test=fiche-etape-soumettre]").first.click()
        page.locator("[data-test=fiche-enfant-statut]", has_text="Soumise").wait_for()
        page.locator("[data-test=fiche-chronologie]").scroll_into_view_if_needed()
        shot(page, "57-enfant-soumis")

        # The chef de service validates it.
        logout(page)
        login(page, "demo.chef-personnel")
        page.goto(f"{BASE}/validations")
        page.locator("[data-test=action-valider]").first.click()
        page.locator("[data-test=validation-confirmer]").click()
        page.locator("[data-test=validations-vide]").wait_for()

    # --- End of dependant status (creates one: take these against the scratch servers) --
    FIN_SHOTS = {"59-fin-qualite-ajouter", "60-fin-qualite-brouillon", "61-epouse-divorcee"}
    if not only or only & FIN_SHOTS:
        def agent_id(matricule: str) -> int:
            rows = api("GET", f"/api/agents/?q={matricule}&statut=")["results"]
            return one(rows, matricule=matricule)["id"]

        logout(page)
        login(page, "demo.personnel")

        # A child marries: record the end, attach the certificate, submit.
        mukendi = agent_id("ARPTC/0001/2008")
        page.goto(f"{BASE}/agents/{mukendi}")
        sarah = page.locator("[data-test=fiche-enfant]", has_text="Sarah")
        sarah.locator("[data-test=fiche-fin-ajouter]").click()
        page.locator("[data-test=fin-dialog]").wait_for()
        page.locator("#fin-motif-mariage_enfant").click()
        page.locator("[data-test=fin-date] input").fill("12/07/2025")
        page.keyboard.press("Escape")
        shot(page, "59-fin-qualite-ajouter")
        page.locator("[data-test=fin-enregistrer]").click()
        page.locator("[data-test=fiche-fin-statut]").wait_for()
        page.wait_for_load_state("networkidle")
        page.locator("[data-test=fiche-dependants]").scroll_into_view_if_needed()
        shot(page, "60-fin-qualite-brouillon")
        evenements = api("GET", f"/api/agents/{mukendi}/evenements/")
        fin = one(evenements, modele="findependance")
        types_document = api("GET", "/api/referentiels/types-document/")
        document = api("POST", f"/api/agents/{mukendi}/documents/", multipart={
            "type_document": str(one(types_document, code="AMA")["id"]),
            "fichier": {"name": "Acte de mariage Sarah Mukendi.pdf",
                        "mimeType": "application/pdf",
                        "buffer": b"%PDF-1.4 acte de mariage Sarah Mukendi"},
        })  # fmt: skip
        api("POST", f"/api/agents/{mukendi}/evenements/findependance/{fin['id']}/pieces/",
            data={"document": document["id"]})  # fmt: skip
        page.reload()
        page.locator("[data-test=fiche-etape-soumettre]").first.click()
        page.locator("[data-test=fiche-fin-statut]", has_text="Soumise").wait_for()

        # A divorced wife: shown as ended, and a new wife can be added.
        page.goto(f"{BASE}/agents/{agent_id('ARPTC/0005/2012')}")
        page.locator("[data-test=fiche-fin]").wait_for()
        page.wait_for_load_state("networkidle")
        page.locator("[data-test=fiche-dependants]").scroll_into_view_if_needed()
        shot(page, "61-epouse-divorcee")

        # The chef de service validates the child's end.
        logout(page)
        login(page, "demo.chef-personnel")
        page.goto(f"{BASE}/validations")
        page.locator("[data-test=action-valider]").first.click()
        page.locator("[data-test=validation-confirmer]").click()
        page.locator("[data-test=validations-vide]").wait_for()

    # --- Data import (imports the demo file: take these against the scratch servers) --
    IMPORT_SHOTS = {"62-import-page", "63-import-erreurs", "64-import-pret", "65-import-fait"}
    if not only or only & IMPORT_SHOTS:
        demo = REPO / "docs" / "demo"
        logout(page)
        login(page, "demo.direction")
        page.goto(f"{BASE}/agents/import")
        page.locator("[data-test=import-modele]").wait_for()
        page.wait_for_load_state("networkidle")
        shot(page, "62-import-page")
        page.locator("[data-test=import-fichier]").set_input_files(
            str(demo / "import-dossiers-erreurs.xlsx")
        )
        page.locator("[data-test=import-verifier]").click()
        page.locator("[data-test=import-erreurs]").wait_for()
        shot(page, "63-import-erreurs", full_page=True)
        page.locator("[data-test=import-fichier]").set_input_files(
            str(demo / "import-dossiers.xlsx")
        )
        page.locator("[data-test=import-verifier]").click()
        page.locator("[data-test=import-pret]").wait_for()
        shot(page, "64-import-pret")
        page.locator("[data-test=import-importer]").click()
        page.locator("[data-test=import-historique]").wait_for()
        page.locator("[data-test=import-enregistre]").wait_for()
        shot(page, "65-import-fait")

    # --- Promotions (creates one: take these against the scratch servers) ------
    CARRIERE_SHOTS = {"66-fiche-carriere", "67-classement-ajouter", "68-classement-brouillon"}
    if not only or only & CARRIERE_SHOTS:
        def agent_id(matricule: str) -> int:
            rows = api("GET", f"/api/agents/?q={matricule}&statut=")["results"]
            return one(rows, matricule=matricule)["id"]

        logout(page)
        login(page, "demo.carriere")
        page.goto(f"{BASE}/agents/{agent_id('ARPTC/0008/2016')}")
        page.locator("[data-test=carriere-ligne]").first.wait_for()
        page.wait_for_load_state("networkidle")
        page.locator("[data-test=fiche-carriere]").scroll_into_view_if_needed()
        shot(page, "66-fiche-carriere")

    if not only or only & {"67-classement-ajouter", "68-classement-brouillon"}:
        # A promotion from AGE to AEP, with its decision.
        page.goto(f"{BASE}/agents/{agent_id('ARPTC/0009/2018')}")
        page.locator("[data-test=carriere-ajouter]").click()
        page.locator("[data-test=classement-dialog]").wait_for()
        page.locator("[data-test=c-date-effet] input").fill("01/11/2026")
        page.keyboard.press("Escape")
        page.locator("[data-test=c-grade]").click()
        page.get_by_role("option", name=re.compile("^AEP")).click()
        page.locator("[data-test=c-echelon]").click()
        page.get_by_role("option", name="Échelon 1").click()
        page.locator("[data-test=c-reference]").fill("DEC/DG/2026/171")
        page.locator("[data-test=c-date-decision] input").fill("05/11/2026")
        page.keyboard.press("Escape")
        shot(page, "67-classement-ajouter")
        page.locator("[data-test=classement-enregistrer]").click()
        page.locator("[data-test=carriere-statut]").wait_for()
        page.wait_for_load_state("networkidle")
        page.locator("[data-test=fiche-carriere]").scroll_into_view_if_needed()
        shot(page, "68-classement-brouillon")

    # --- Transfers (creates one: take these against the scratch servers) -------
    POSTE_SHOTS = {"69-fiche-postes", "70-affectation-ajouter", "71-affectation-brouillon"}
    if not only or only & POSTE_SHOTS:
        def agent_id(matricule: str) -> int:
            rows = api("GET", f"/api/agents/?q={matricule}&statut=")["results"]
            return one(rows, matricule=matricule)["id"]

        logout(page)
        login(page, "demo.carriere")
        page.goto(f"{BASE}/agents/{agent_id('ARPTC/0004/2011')}")
        page.locator("[data-test=poste-ligne]").first.wait_for()
        page.wait_for_load_state("networkidle")
        page.locator("[data-test=fiche-carriere]").scroll_into_view_if_needed()
        shot(page, "69-fiche-postes")

    if not only or only & {"70-affectation-ajouter", "71-affectation-brouillon"}:
        # The driver of the Logistique service moves to Administration du personnel.
        page.goto(f"{BASE}/agents/{agent_id('ARPTC/0009/2018')}")
        page.locator("[data-test=poste-ajouter]").click()
        page.locator("[data-test=affectation-dialog]").wait_for()
        page.locator("[data-test=a-date-effet] input").fill("01/11/2026")
        page.keyboard.press("Escape")
        page.locator("[data-test=a-unite]").click()
        page.locator(".p-treeselect-overlay input").fill("DRH-ADM")
        # The filter keeps the parent collapsed: open it, then pick the service.
        page.get_by_role("treeitem", name="DRH — Direction des Ressources humaines").locator(
            ".p-tree-node-toggle-button").first.click()  # fmt: skip
        page.get_by_role("treeitem", name="DRH-ADM — Service Administration du personnel").locator(
            ".p-tree-node-label").first.click()  # fmt: skip
        page.locator("[data-test=a-reference]").fill("DEC/DG/2026/176")
        page.locator("[data-test=a-date-decision] input").fill("20/10/2026")
        page.keyboard.press("Escape")
        shot(page, "70-affectation-ajouter")
        page.locator("[data-test=affectation-enregistrer]").click()
        page.locator("[data-test=poste-statut]").wait_for()
        page.wait_for_load_state("networkidle")
        page.locator("[data-test=fiche-carriere]").scroll_into_view_if_needed()
        shot(page, "71-affectation-brouillon")

    # --- Interims (creates one: take these against the scratch servers) --------
    INTERIM_SHOTS = {"72-fiche-interims", "73-interim-ajouter", "74-interim-brouillon"}
    if not only or only & INTERIM_SHOTS:
        def agent_id(matricule: str) -> int:
            rows = api("GET", f"/api/agents/?q={matricule}&statut=")["results"]
            return one(rows, matricule=matricule)["id"]

        logout(page)
        login(page, "demo.carriere")
        # Mbuyi holds the Direction technique by interim (create_demo_agents).
        page.goto(f"{BASE}/agents/{agent_id('ARPTC/0004/2011')}")
        page.locator("[data-test=interim-ligne]").first.wait_for()
        page.wait_for_load_state("networkidle")
        page.locator("[data-test=fiche-carriere]").scroll_into_view_if_needed()
        shot(page, "72-fiche-interims")

    if not only or only & {"73-interim-ajouter", "74-interim-brouillon"}:
        # Tshibangu holds the post of the chef of bureau Gestion des carrières from today.
        aujourdhui = date.today()
        fin = date.fromordinal(aujourdhui.toordinal() + 20)
        page.goto(f"{BASE}/agents/{agent_id('ARPTC/0007/2015')}")
        page.locator("[data-test=interim-ajouter]").click()
        page.locator("[data-test=interim-dialog]").wait_for()
        page.locator("[data-test=i-date-debut] input").fill(aujourdhui.strftime("%d/%m/%Y"))
        page.keyboard.press("Escape")
        page.locator("[data-test=i-date-fin] input").fill(fin.strftime("%d/%m/%Y"))
        page.keyboard.press("Escape")
        page.locator("[data-test=i-unite]").click()
        page.locator(".p-treeselect-overlay input").fill("DRH-CAR-GES")
        # The filter keeps the parents collapsed: open them, then pick the bureau.
        page.get_by_role("treeitem", name="DRH — Direction des Ressources humaines").locator(
            ".p-tree-node-toggle-button").first.click()  # fmt: skip
        page.get_by_role("treeitem", name="DRH-CAR — Service Gestion de carrière").locator(
            ".p-tree-node-toggle-button").first.click()  # fmt: skip
        page.get_by_role("treeitem", name="DRH-CAR-GES — Bureau Gestion des carrières").locator(
            ".p-tree-node-label").first.click()  # fmt: skip
        page.locator("[data-test=i-fonction]").click()
        page.get_by_role("option", name="Chef de bureau").click()
        page.locator("[data-test=interim-titulaire]").wait_for()
        page.locator("[data-test=i-reference]").fill("DEC/DG/2026/190")
        page.locator("[data-test=i-date-decision] input").fill(aujourdhui.strftime("%d/%m/%Y"))
        page.keyboard.press("Escape")
        shot(page, "73-interim-ajouter")
        page.locator("[data-test=interim-enregistrer]").click()
        page.locator("[data-test=interim-statut]").wait_for()
        page.wait_for_load_state("networkidle")
        page.locator("[data-test=fiche-carriere]").scroll_into_view_if_needed()
        shot(page, "74-interim-brouillon")

    # --- Suspensions (creates one: take these against the scratch servers) -----
    SUSPENSION_SHOTS = {"75-fiche-positions", "76-renouvellement-refuse",
                        "77-suspension-ajouter", "78-suspension-brouillon"}  # fmt: skip
    if not only or only & SUSPENSION_SHOTS:
        def agent_id(matricule: str) -> int:
            rows = api("GET", f"/api/agents/?q={matricule}&statut=")["results"]
            return one(rows, matricule=matricule)["id"]

        logout(page)
        login(page, "demo.carriere")
        # Ngalula is en disponibilité, already renewed once (create_demo_agents).
        page.goto(f"{BASE}/agents/{agent_id('ARPTC/0010/2020')}")
        page.locator("[data-test=position-ligne]").first.wait_for()
        page.wait_for_load_state("networkidle")
        page.locator("[data-test=positions-liste]").scroll_into_view_if_needed()
        shot(page, "75-fiche-positions")
        page.locator("[data-test=position-renouveler]").click()
        page.locator("[data-test=suspension-dialog]").wait_for()
        debut = page.locator("[data-test=s-date-debut] input").input_value()
        jour, mois, annee = (int(x) for x in debut.split("/"))
        page.locator("[data-test=s-date-fin] input").fill(f"{jour:02d}/{mois:02d}/{annee + 1}")
        page.keyboard.press("Escape")
        page.locator("[data-test=s-reference]").fill("DEC/DG/2026/199")
        page.locator("[data-test=s-date-decision] input").fill(date.today().strftime("%d/%m/%Y"))
        page.keyboard.press("Escape")
        page.locator("[data-test=suspension-enregistrer]").click()
        page.locator("[data-test=suspension-renouvellement-erreur]").wait_for()
        shot(page, "76-renouvellement-refuse")
        page.keyboard.press("Escape")

    if not only or only & {"77-suspension-ajouter", "78-suspension-brouillon"}:
        # The chef of service Gestion de carrière puts the chef of bureau en disponibilité
        # from today: her own superior, the directeur, validates it.
        logout(page)
        login(page, "demo.chef-carriere")
        aujourdhui = date.today()
        fin = aujourdhui.replace(year=aujourdhui.year + 1) - timedelta(days=1)
        page.goto(f"{BASE}/agents/{agent_id('ARPTC/0013/2019')}")
        page.locator("[data-test=position-ajouter]").click()
        page.locator("[data-test=suspension-dialog]").wait_for()
        page.locator("[data-test=s-type]").click()
        page.get_by_role("option", name="Mise en disponibilité").click()
        page.locator("[data-test=s-date-debut] input").fill(aujourdhui.strftime("%d/%m/%Y"))
        page.keyboard.press("Escape")
        page.locator("[data-test=s-date-fin] input").fill(fin.strftime("%d/%m/%Y"))
        page.keyboard.press("Escape")
        page.locator("[data-test=s-reference]").fill("DEC/DG/2026/200")
        page.locator("[data-test=s-date-decision] input").fill(aujourdhui.strftime("%d/%m/%Y"))
        page.keyboard.press("Escape")
        shot(page, "77-suspension-ajouter")
        page.locator("[data-test=suspension-enregistrer]").click()
        page.locator("[data-test=position-statut]").wait_for()
        page.wait_for_load_state("networkidle")
        page.locator("[data-test=positions-liste]").scroll_into_view_if_needed()
        shot(page, "78-suspension-brouillon")

    # --- Sanctions and distinctions (creates two: take these against the scratch servers) ---
    SANCTION_SHOTS = {"83-fiche-sanctions", "84-sanction-ajouter", "85-sanction-brouillon",
                      "86-distinction-ajouter", "87-fiche-sanctions-lecteur",
                      "88-referentiels-sanctions"}  # fmt: skip
    if not only or only & SANCTION_SHOTS:
        def agent_id(matricule: str) -> int:
            rows = api("GET", f"/api/agents/?q={matricule}&statut=")["results"]
            return one(rows, matricule=matricule)["id"]

        def decisions(name: str) -> None:
            page.wait_for_load_state("networkidle")
            box = page.locator("[data-test=decisions-liste]").bounding_box()
            page.mouse.wheel(0, box["y"] - 140)
            page.wait_for_timeout(300)
            shot(page, name)

        logout(page)
        login(page, "demo.carriere")
        # Bahati: a validated blâme, a distinction, a retenue awaiting approval.
        bahati = agent_id("ARPTC/0005/2012")
        page.goto(f"{BASE}/agents/{bahati}")
        page.locator("[data-test=decision-ligne]").first.wait_for()
        decisions("83-fiche-sanctions")

    if not only or only & {"84-sanction-ajouter", "85-sanction-brouillon"}:
        # A two-week mise à pied from today, with its deduction.
        aujourdhui = date.today()
        page.locator("[data-test=sanction-ajouter]").click()
        page.locator("[data-test=sanction-dialog]").wait_for()
        page.locator("[data-test=sa-type]").click()
        page.get_by_role("option", name="Mise à pied").click()
        page.locator("[data-test=sa-date-effet] input").fill(aujourdhui.strftime("%d/%m/%Y"))
        page.keyboard.press("Escape")
        fin = aujourdhui + timedelta(days=13)
        page.locator("[data-test=sa-date-fin] input").fill(fin.strftime("%d/%m/%Y"))
        page.keyboard.press("Escape")
        page.locator("[data-test=sa-taux] input").fill("100")
        page.locator("[data-test=sa-mois] input").fill("1")
        page.locator("[data-test=sa-motif]").fill("Abandon de poste du 2 au 6 novembre")
        page.locator("[data-test=sa-reference]").fill("DEC/DG/2026/210")
        page.locator("[data-test=sa-date-decision] input").fill(aujourdhui.strftime("%d/%m/%Y"))
        page.keyboard.press("Escape")
        page.wait_for_timeout(500)
        shot(page, "84-sanction-ajouter")
        page.locator("[data-test=sanction-enregistrer]").click()
        page.locator("[data-test=sanction-dialog]").wait_for(state="hidden")
        page.locator("[data-test=decision-corriger]").first.wait_for()
        decisions("85-sanction-brouillon")

    if not only or "86-distinction-ajouter" in only:
        aujourdhui = date.today()
        page.locator("[data-test=distinction-ajouter]").click()
        page.locator("[data-test=distinction-dialog]").wait_for()
        page.locator("[data-test=di-type]").click()
        page.get_by_role("option", name="Prime exceptionnelle").click()
        page.locator("[data-test=di-date-effet] input").fill(aujourdhui.strftime("%d/%m/%Y"))
        page.keyboard.press("Escape")
        page.locator("[data-test=di-montant] input").fill("250000")
        page.locator("[data-test=di-motif]").fill("Bilan des autorisations 2026")
        page.locator("[data-test=di-reference]").fill("DEC/DG/2026/211")
        page.locator("[data-test=di-date-decision] input").fill(aujourdhui.strftime("%d/%m/%Y"))
        page.keyboard.press("Escape")
        page.wait_for_timeout(500)
        shot(page, "86-distinction-ajouter")
        page.locator("[data-test=distinction-enregistrer]").dispatch_event("click")
        page.locator("[data-test=distinction-dialog]").wait_for(state="hidden")

    if not only or "87-fiche-sanctions-lecteur" in only:
        # Social reads the agent file but not the sanctions (sanctions and distinctions D14).
        logout(page)
        login(page, "demo.social")
        page.goto(f"{BASE}/agents/{agent_id('ARPTC/0005/2012')}")
        page.locator("[data-test=decision-ligne]").first.wait_for()
        decisions("87-fiche-sanctions-lecteur")

    if not only or "88-referentiels-sanctions" in only:
        logout(page)
        login(page, "demo.carriere")
        page.goto(f"{BASE}/referentiels")
        page.locator("[data-test=tab-sanctions]").click()
        page.locator("[data-test=types-sanction] tbody tr").first.wait_for()
        page.wait_for_load_state("networkidle")
        shot(page, "88-referentiels-sanctions")

    # --- Absence types (read only) ---
    if not only or "96-referentiels-absences" in only:
        logout(page)
        login(page, "demo.carriere")
        page.goto(f"{BASE}/referentiels")
        page.locator("[data-test=tab-absences]").click()
        page.locator("[data-test=absences] tbody tr").first.wait_for()
        page.wait_for_load_state("networkidle")
        shot(page, "96-referentiels-absences")

    # --- Absences (read only, the dialog is not saved) ---
    if not only or "97-absences" in only:
        logout(page)
        login(page, "demo.personnel")
        page.goto(f"{BASE}/agents/absences")
        page.locator("[data-test=absences] tbody tr").first.wait_for()
        page.wait_for_load_state("networkidle")
        shot(page, "97-absences")

    if not only or only & {"98-fiche-absences", "99-absence-ajouter"}:
        logout(page)
        login(page, "demo.personnel")
        # Ilunga: a validated congé annuel and a maladie cut short by an early return.
        rows = api("GET", "/api/agents/?q=ARPTC/0003/2010&statut=")["results"]
        page.goto(f"{BASE}/agents/{one(rows, matricule='ARPTC/0003/2010')['id']}#absences")
        page.locator("[data-test=absence]").first.wait_for()
        page.wait_for_load_state("networkidle")
        box = page.locator("[data-test=fiche-absences]").bounding_box()
        page.mouse.wheel(0, box["y"] - 140)
        page.wait_for_timeout(300)
        shot(page, "98-fiche-absences")
        aujourdhui = date.today()
        page.locator("[data-test=absence-ajouter]").click()
        page.locator("[data-test=absence-dialog]").wait_for()
        page.locator("[data-test=ab-type]").click()
        page.get_by_role("option", name="Maladie").click()
        debut, fin = aujourdhui + timedelta(days=20), aujourdhui + timedelta(days=24)
        page.locator("[data-test=ab-debut] input").fill(debut.strftime("%d/%m/%Y"))
        page.keyboard.press("Escape")
        page.locator("[data-test=ab-fin] input").fill(fin.strftime("%d/%m/%Y"))
        page.keyboard.press("Escape")
        page.locator("[data-test=ab-motif]").fill("Intervention chirurgicale programmée")
        page.wait_for_timeout(500)
        shot(page, "99-absence-ajouter")

    # --- Annual leave (read only, the dialog is not saved) ---
    if not only or "100-referentiels-feries" in only:
        logout(page)
        login(page, "demo.carriere")
        page.goto(f"{BASE}/referentiels")
        page.locator("[data-test=tab-feries]").click()
        page.locator("[data-test=feries] tbody tr").first.wait_for()
        page.wait_for_load_state("networkidle")
        shot(page, "100-referentiels-feries")

    if not only or only & {"101-fiche-conge", "102-absence-solde"}:
        logout(page)
        login(page, "demo.personnel")

        def conge_de(matricule: str) -> None:
            rows = api("GET", f"/api/agents/?q={matricule}&statut=")["results"]
            page.goto(f"{BASE}/agents/{one(rows, matricule=matricule)['id']}#conge-annuel")
            page.locator("[data-test=conge-termes]").wait_for()
            page.wait_for_load_state("networkidle")
            box = page.locator("[data-test=fiche-conge]").bounding_box()
            page.mouse.wheel(0, box["y"] - 140)
            page.wait_for_timeout(300)

        # Lokwa: an opening balance, seniority days, a validated leave and a maladie.
        conge_de("ARPTC/0006/2014")
        shot(page, "101-fiche-conge")
        # Kalala: a negative opening balance and a long leave already beyond it.
        conge_de("ARPTC/0013/2019")
        aujourdhui = date.today()
        page.locator("[data-test=absence-ajouter]").click()
        page.locator("[data-test=absence-dialog]").wait_for()
        page.locator("[data-test=ab-type]").click()
        page.get_by_role("option", name="Congé annuel").click()
        debut, fin = aujourdhui + timedelta(days=100), aujourdhui + timedelta(days=104)
        page.locator("[data-test=ab-debut] input").fill(debut.strftime("%d/%m/%Y"))
        page.keyboard.press("Escape")
        page.locator("[data-test=ab-fin] input").fill(fin.strftime("%d/%m/%Y"))
        page.keyboard.press("Escape")
        page.locator("[data-test=ab-motif]").fill("Congé annuel, seconde partie")
        page.locator("[data-test=ab-au-dela]").wait_for()
        page.wait_for_timeout(300)
        shot(page, "102-absence-solde")

    if not only or "103-validations-au-dela" in only:
        logout(page)
        login(page, "demo.direction")
        page.goto(f"{BASE}/validations")
        page.locator("[data-test=validation-motif-approbation]").first.wait_for()
        page.wait_for_load_state("networkidle")
        shot(page, "103-validations-au-dela")

    if not only or "104-planning-conges" in only:
        logout(page)
        login(page, "demo.personnel")
        page.goto(f"{BASE}/agents/conges")
        page.locator("[data-test=planning-grille]").wait_for()
        # The month the demo leave overlap most: 35 days from today.
        aujourdhui = date.today()
        cible = aujourdhui + timedelta(days=35)
        for _ in range((cible.year - aujourdhui.year) * 12 + cible.month - aujourdhui.month):
            page.locator("[data-test=planning-suivant]").click()
            page.wait_for_load_state("networkidle")
        page.wait_for_timeout(300)
        shot(page, "104-planning-conges")

    # --- Sick and maternity leave (read only, the dialogs are not saved) ---
    if not only or only & {"105-absence-maladie", "106-absence-maternite"}:
        logout(page)
        login(page, "demo.personnel")

        def nouvelle_absence(matricule: str, type_: str, debut: int, fin=None) -> None:
            rows = api("GET", f"/api/agents/?q={matricule}&statut=")["results"]
            page.goto(f"{BASE}/agents/{one(rows, matricule=matricule)['id']}#absences")
            page.locator("[data-test=absences-liste], [data-test=absences-vide]").wait_for()
            page.wait_for_load_state("networkidle")
            page.locator("[data-test=absence-ajouter]").click()
            page.locator("[data-test=absence-dialog]").wait_for()
            page.locator("[data-test=ab-type]").click()
            page.get_by_role("option", name=type_).click()
            for champ, n in (("ab-debut", debut), ("ab-fin", fin)):
                if n is not None:
                    jour = date.today() + timedelta(days=n)
                    page.locator(f"[data-test={champ}] input").fill(jour.strftime("%d/%m/%Y"))
                    page.keyboard.press("Escape")

        # Bahati: on sick leave, close to six months of cumul.
        nouvelle_absence("ARPTC/0005/2012", "Maladie", 16, 45)
        page.locator("[data-test=ab-maladie-au-dela]").wait_for()
        shot(page, "105-absence-maladie")
        nouvelle_absence("ARPTC/0002/2008", "Maternité", 60)
        prevue = date.today() + timedelta(days=90)
        page.locator("[data-test=ab-naissance-prevue] input").fill(prevue.strftime("%d/%m/%Y"))
        page.keyboard.press("Escape")
        page.locator("[data-test=ab-duree]").wait_for()
        shot(page, "106-absence-maternite")

    # --- Absences for pay (the statement and the grid are not submitted) ---
    if not only or only & {"107-absences-paie", "108-releve-soumettre", "109-saisie-mois"}:
        logout(page)
        login(page, "demo.personnel")
        page.goto(f"{BASE}/agents/absences-paie")
        page.locator("[data-test=paie-corrections]").wait_for()
        page.wait_for_load_state("networkidle")
        tall(page, "107-absences-paie")
        page.locator("[data-test=paie-soumettre]").click()
        page.locator("[data-test=releve-avertissement]").wait_for()
        shot(page, "108-releve-soumettre")
        page.goto(f"{BASE}/agents/absences-paie/saisie")
        page.locator("[data-test=saisie-unite]").click()
        page.locator(".p-tree-node-label", has_text="ressources humaines").first.click()
        page.locator("[data-test=saisie-grille]").wait_for()
        page.locator("[data-test=saisie-type]").click()
        page.get_by_role("option", name="Absence injustifiée").click()
        for ligne, rangs in ((1, (3, 4, 5)), (3, (8,))):
            cases = page.locator("[data-test=saisie-grille] tbody tr").nth(ligne).locator("button")
            for rang in rangs:
                cases.nth(rang).click()
        shot(page, "109-saisie-mois")

    # --- Overtime (the dialog is not saved) ---
    if not only or only & {"110-referentiels-heures", "111-heures-sup", "112-heures-dialog",
                           "113-fiche-heures"}:
        logout(page)
        login(page, "demo.personnel")
        page.goto(f"{BASE}/referentiels")
        page.locator("[data-test=tab-majorations]").click()
        page.locator("[data-test=majorations] tbody tr").first.wait_for()
        shot(page, "110-referentiels-heures")
        page.goto(f"{BASE}/agents/heures-sup")
        page.locator("[data-test=heures-agent]").first.wait_for()
        shot(page, "111-heures-sup")
        page.locator("[data-test=heures-ajouter]").click()
        for matricule in ("0014", "0011"):
            page.locator("#heures-agents").press_sequentially(matricule)
            page.locator(".p-autocomplete-option", has_text=matricule).click()
        # A Saturday night last month, when the first agent is already near the ceiling.
        fin = date.today().replace(day=1) - timedelta(days=1)
        samedi = fin - timedelta(days=(fin.weekday() - 5) % 7)
        page.locator("[data-test=heures-date] input").fill(samedi.strftime("%d/%m/%Y"))
        page.keyboard.press("Escape")
        for champ, heure in (("heures-debut", "18:00"), ("heures-fin", "02:00")):
            page.locator(f"[data-test={champ}]").click()
            page.get_by_role("option", name=heure).last.click()
            page.wait_for_timeout(300)  # the list closes before the next opens
        page.locator("[data-test=heures-travail]").fill("Mise à jour des serveurs")
        page.locator("[data-test=heures-au-dela]").wait_for()
        shot(page, "112-heures-dialog")
        page.goto(f"{BASE}/agents/heures-sup")
        page.locator("[data-test=heures-agent]", has_text="0014").first.click()
        page.locator("[data-test=heures-ligne]").first.wait_for()
        page.wait_for_load_state("networkidle")
        page.locator("[data-test=fiche-heures]").scroll_into_view_if_needed()
        shot(page, "113-fiche-heures")

    # --- The attendance report of last month (read only) ---
    if not only or only & {"114-presences", "115-presences-services"}:
        logout(page)
        login(page, "demo.personnel")
        page.goto(f"{BASE}/personnel")
        page.locator("[data-test=presences-liste]").wait_for()
        page.locator("[data-test=presences-precedent]").click()
        page.locator("[data-test=presences-liste] tbody tr").first.wait_for()
        page.wait_for_load_state("networkidle")
        page.wait_for_timeout(400)
        shot(page, "114-presences")
        page.get_by_role("button", name="Par service").click()
        page.wait_for_timeout(300)
        shot(page, "115-presences-services")

    # --- Interns (read only, the dialog is not saved) ---
    if not only or only & {"116-types-stage", "117-stagiaires", "118-stagiaire-ajouter",
                           "119-stagiaire", "120-attestation", "121-primes"}:  # fmt: skip
        logout(page)
        login(page, "demo.personnel")
        page.goto(f"{BASE}/referentiels")
        page.locator("[data-test=tab-types-stage]").click()
        page.wait_for_load_state("networkidle")
        shot(page, "116-types-stage")
        page.goto(f"{BASE}/stagiaires")
        page.locator("[data-test=stages-stagiaire]").first.wait_for()
        shot(page, "117-stagiaires")
        page.locator("[data-test=stages-ajouter]").click()
        page.locator("[data-test=s-nom]").fill("Mbala")
        page.locator("[data-test=s-naissance] input").fill("04/05/2002")
        page.keyboard.press("Tab")
        page.locator("[data-test=stagiaire-doublons]").wait_for()
        page.locator("[data-test=s-lieu_naissance]").click()  # closes the calendar
        shot(page, "118-stagiaire-ajouter")
        page.keyboard.press("Escape")
        page.goto(f"{BASE}/stagiaires")
        page.locator("[data-test=stages-stagiaire]", has_text="Mbala").click()
        page.locator("[data-test=stagiaire-nom]").wait_for()
        page.wait_for_load_state("networkidle")
        shot(page, "119-stagiaire")
        page.goto(f"{BASE}/stagiaires")
        page.locator("[data-test=stages-stagiaire]", has_text="Tshibangu").click()
        page.locator("[data-test=stage-attestation] a").click()
        page.locator("[data-test=attestation]").wait_for()
        shot(page, "120-attestation")
        page.goto(f"{BASE}/stagiaires/primes")
        page.locator("[data-test=primes] tbody tr").first.wait_for()
        page.wait_for_load_state("networkidle")
        shot(page, "121-primes")

    # Day labourers (read only, nothing is saved): the register, the entry, a person's page and
    # this month's grid with its statement and the correction of last month.
    if not only or only & {"122-journaliers", "123-journalier-ajouter", "124-journalier",
                           "125-jours-prestes"}:  # fmt: skip
        logout(page)
        login(page, "demo.personnel")
        page.goto(f"{BASE}/journaliers")
        page.locator("[data-test=journaliers-nom]").first.wait_for()
        shot(page, "122-journaliers")
        page.locator("[data-test=journaliers-ajouter]").click()
        page.locator("[data-test=s-nom]").fill("Makiese")
        page.locator("[data-test=s-naissance] input").fill("18/03/1994")
        page.keyboard.press("Tab")
        page.locator("[data-test=journalier-doublons]").wait_for()
        page.locator("[data-test=s-lieu_naissance]").click()  # closes the calendar
        shot(page, "123-journalier-ajouter")
        page.keyboard.press("Escape")
        page.goto(f"{BASE}/journaliers")
        page.locator("[data-test=journaliers-nom]", has_text="Makiese").click()
        page.locator("[data-test=journalier-nom]").wait_for()
        page.wait_for_load_state("networkidle")
        shot(page, "124-journalier")
        page.goto(f"{BASE}/journaliers/jours")
        page.locator("[data-test=jours-grille]").wait_for()
        page.wait_for_load_state("networkidle")
        shot(page, "125-jours-prestes")

    # --- Alerts (read only, the dialog is not saved; before the exit shots retire Ilunga,
    # whose children David and Esther reach 25 within 90 and 30 days) ---
    if not only or "89-alertes" in only:
        logout(page)
        login(page, "demo.personnel")
        page.goto(f"{BASE}/alertes")
        page.locator("[data-test=alertes] tbody tr").first.wait_for()
        page.wait_for_load_state("networkidle")
        shot(page, "89-alertes")

    # The career alerts (career alerts): the demo probation, interim, suspension, contract
    # and retirements, as Gestion de carrière reads them.
    if not only or "92-alertes-carriere" in only:
        logout(page)
        login(page, "demo.carriere")
        page.goto(f"{BASE}/alertes")
        page.locator("[data-test=alertes] tbody tr").first.wait_for()
        page.wait_for_load_state("networkidle")
        shot(page, "92-alertes-carriere")

    # Notifications (4.4): the dashboard card, the bell's panel and the preferences, as
    # Gestion de carrière sees them before marking anything seen.
    if not only or only & {"93-mes-alertes", "94-cloche", "95-preferences"}:
        logout(page)
        login(page, "demo.carriere")
        page.goto(f"{BASE}/")
        page.locator("[data-test=mes-alertes-ligne]").first.wait_for()
        page.wait_for_load_state("networkidle")
        shot(page, "93-mes-alertes")
        page.locator("[data-test=cloche]").click()
        page.locator("[data-test=cloche-alerte]").first.wait_for()
        page.wait_for_timeout(300)
        shot(page, "94-cloche")
        page.keyboard.press("Escape")
        page.goto(f"{BASE}/compte/preferences")
        page.locator("[data-test=resume-quotidien]").wait_for()
        page.wait_for_load_state("networkidle")
        shot(page, "95-preferences")

    if not only or only & {"90-referentiels-alertes", "91-type-alerte-modifier"}:
        logout(page)
        login(page, "demo.admin")
        page.goto(f"{BASE}/referentiels")
        page.locator("[data-test=tab-alertes]").click()
        page.locator("[data-test=types-alerte] tbody tr").first.wait_for()
        page.wait_for_load_state("networkidle")
        shot(page, "90-referentiels-alertes")
        page.locator("[data-test=type-alerte-modifier]").first.click()
        page.locator("[data-test=type-alerte-form]").wait_for()
        page.locator("[data-test=type-alerte-delais]").fill("120, 60, 30")
        page.wait_for_timeout(300)
        shot(page, "91-type-alerte-modifier")
        page.keyboard.press("Escape")

    # --- Retirement forecast (read only; before the exit shots retire Ilunga) ---
    RETRAITE_SHOTS = {"81-retraites", "82-fiche-retraite"}
    if not only or only & RETRAITE_SHOTS:
        logout(page)
        login(page, "demo.carriere")
        # Uwimana overdue, Ilunga within 3 months, Lokwa within 12 (create_demo_agents).
        page.goto(f"{BASE}/agents/retraites")
        page.locator("[data-test=retraites-annee]").first.wait_for()
        page.wait_for_load_state("networkidle")
        tall(page, "81-retraites")
        page.get_by_role("link", name="Ilunga Kasongo Jean-Pierre").click()
        page.locator("[data-test=fiche-retraite]").wait_for()
        page.wait_for_load_state("networkidle")
        box = page.locator("header", has=page.locator("[data-test=fiche-retraite]")).bounding_box()
        shot(page, "82-fiche-retraite", clip={"x": box["x"] - 16, "y": box["y"] - 16,
                                              "width": box["width"] + 32,
                                              "height": box["height"] + 32})

    # --- Exit (creates one: take these against the scratch servers) ------------
    SORTIE_SHOTS = {"79-fiche-sortie", "80-sortie-ajouter"}
    if not only or only & SORTIE_SHOTS:
        def agent_id(matricule: str) -> int:
            rows = api("GET", f"/api/agents/?q={matricule}&statut=")["results"]
            return one(rows, matricule=matricule)["id"]

        logout(page)
        login(page, "demo.carriere")
        # Mavungu retired at the end of last month (create_demo_agents).
        page.goto(f"{BASE}/agents/{agent_id('ARPTC/0009/2018')}")
        page.locator("[data-test=sortie-bloc]").wait_for()
        page.wait_for_load_state("networkidle")
        shot(page, "79-fiche-sortie")

    if not only or "80-sortie-ajouter" in only:
        # Ilunga, directeur technique, retires: his last day was yesterday.
        hier = date.fromordinal(date.today().toordinal() - 1)
        page.goto(f"{BASE}/agents/{agent_id('ARPTC/0003/2010')}")
        page.locator("[data-test=sortie-ajouter]").click()
        page.locator("[data-test=sortie-dialog]").wait_for()
        page.locator("[data-test=so-motif]").click()
        page.get_by_role("option", name="Retraite pour limite d'âge").click()
        page.locator("[data-test=so-date] input").fill(hier.strftime("%d/%m/%Y"))
        page.keyboard.press("Escape")
        page.locator("[data-test=so-reference]").fill("DEC/DG/2026/205")
        page.locator("[data-test=so-date-decision] input").fill(hier.strftime("%d/%m/%Y"))
        page.keyboard.press("Escape")
        shot(page, "80-sortie-ajouter")
        page.locator("[data-test=sortie-enregistrer]").click()
        page.locator("[data-test=sortie-statut]").wait_for()

    # --- Access denied (Social cannot open Paie) -----------------------------
    logout(page)
    login(page, "demo.social")
    shot(page, "15-menu-social")
    page.goto(f"{BASE}/paie")
    page.locator("[data-test=access-denied]").wait_for()
    shot(page, "16-access-denied")

    # --- Audit log and Système (Administrateur système) ----------------------
    logout(page)
    login(page, "demo.admin")
    page.goto(f"{BASE}/audit")
    page.locator(".entries").wait_for()
    page.wait_for_load_state("networkidle")
    page.get_by_placeholder("Auteur").fill("Gestion de carrière")
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(600)
    page.locator("[data-test=module-filter]").click()
    page.wait_for_timeout(300)
    box = page.locator(".p-select-overlay").bounding_box()
    # Crop below the open list, keeping only the first rows of the filtered log.
    clip = {"x": 0, "y": 0, "width": 1366, "height": box["y"] + box["height"] + 110}
    shot(page, "17-audit-module-menu", clip=clip)
    page.get_by_role("option", name="Référentiels").click()
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(500)
    shot(page, "18-audit-referentiels")

    rows = page.locator(".entries tbody tr", has_text="Modification")
    rows.filter(has_text="Grade").first.click()
    page.locator("[data-test=audit-panel]").wait_for()
    shot(page, "19-audit-entry")
    page.keyboard.press("Escape")

    page.goto(f"{BASE}/systeme")
    page.locator("[data-test=health]").wait_for()
    shot(page, "20-systeme")

    # --- Narrow screen --------------------------------------------------------
    page.set_viewport_size({"width": 820, "height": 1000})
    page.goto(f"{BASE}/referentiels")
    page.wait_for_load_state("networkidle")
    shot(page, "21-narrow-screen")

    browser.close()
