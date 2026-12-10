"""
TocaZip — download songs and playlists from YouTube, as loose files or in a .zip.

Run with:  python tocazip.py
Requires:  pip install -r requirements.txt   (and ffmpeg for mp3/m4a/... conversion)
"""

from __future__ import annotations

import os
import queue
import re
import subprocess
import sys
import threading
import webbrowser
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import i18n
from i18n import t
import nucleo as n  # importing it already prepares portable mode (PATH, updates)

APP_NAME = "TocaZip"


def _ler_versao() -> str:
    """Version from the build (versao_app.txt) or from the repository's VERSION file."""
    for caminho in (os.path.join(n.pasta_recursos(), "versao_app.txt"),
                    os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "VERSION")):
        try:
            with open(caminho, encoding="utf-8") as f:
                versao = f.read().strip().lstrip("v")
            if versao:
                return versao
        except OSError:
            pass
    return "dev"


VERSION = _ler_versao()

MODOS = (n.MODO_PLAYLIST, n.MODO_INDIVIDUAL, n.MODO_LINKS)
_CHAVE_MODO = {n.MODO_PLAYLIST: "playlist", n.MODO_INDIVIDUAL: "single", n.MODO_LINKS: "links"}


def tm(modo: str, campo: str) -> str:
    """Text of a mode: tm(MODO_LINKS, "button") -> t("mode.links.button")."""
    return t(f"mode.{_CHAVE_MODO[modo]}.{campo}")


def pasta_padrao() -> str:
    for candidata in ("~/Music", "~/Músicas", "~/Downloads"):
        p = os.path.expanduser(candidata)
        if os.path.isdir(p):
            return p
    return os.path.expanduser("~")


def _dicas_nome() -> set[str]:
    """The "(playlist title will be used)" hint in every language."""
    return {txt["form.use_title_hint"] for txt in i18n.TEXTS.values()}


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(f"{APP_NAME} {VERSION}")
        self._definir_icone()
        self.minsize(680, 640)
        self.geometry("760x740")

        self.fila: queue.Queue = queue.Queue()
        self.baixador: n.Baixador | None = None
        self.thread: threading.Thread | None = None
        self._log_linhas: list[tuple[str, str]] = []
        self._raiz: ttk.Frame | None = None

        self.var_modo = tk.StringVar(value=n.MODO_PLAYLIST)
        self._modo_atual = n.MODO_PLAYLIST
        self._nome_links = "tocazip"
        self._nome_digitado = ""
        self.var_rotulo_url = tk.StringVar()
        self.var_dica_url = tk.StringVar()
        self.var_contagem = tk.StringVar()
        self.var_url = tk.StringVar()
        self.var_nome = tk.StringVar(value="")
        self.var_usar_titulo = tk.BooleanVar(value=True)
        self.var_pasta = tk.StringVar(value=pasta_padrao())
        self.formato = "mp3"            # key in n.FORMATOS
        self.qualidade = n.QUALIDADE_PADRAO
        self.afinacao = n.AFINACAO_PADRAO
        self.var_afinacao = tk.StringVar()
        self.var_verificar_versoes = tk.BooleanVar(value=True)
        self.var_formato = tk.StringVar()   # label shown in the combobox
        self.var_qualidade = tk.StringVar()
        self.var_numerar = tk.BooleanVar(value=True)
        self.var_manter = tk.BooleanVar(value=False)
        self.var_status = tk.StringVar()
        self.var_item = tk.StringVar(value="")
        self.var_geral = tk.StringVar(value="")
        self.var_idioma = tk.StringVar()
        self._texto_links_salvo = ""

        self._carregar_config()
        self._montar_interface()
        self._verificar_dependencias()
        if self.var_verificar_versoes.get():
            threading.Thread(target=self._procurar_nova_versao, daemon=True).start()
        self.protocol("WM_DELETE_WINDOW", self._ao_fechar)
        self.after(100, self._processar_fila)

    # ------------------------------------------------------------------
    # Settings (stored in a .json next to the program: portable)
    # ------------------------------------------------------------------
    def _carregar_config(self):
        c = n.carregar_config()
        i18n.set_language(c.get("idioma") or i18n.detect_language())
        if os.path.isdir(c.get("pasta", "")):
            self.var_pasta.set(c["pasta"])

        formato = c.get("formato", "")
        if formato.startswith("original"):  # 1.x saved the Portuguese label
            formato = "original"
        if formato in n.FORMATOS:
            self.formato = formato

        qualidade = str(c.get("qualidade", ""))
        m = re.search(r"\d+", qualidade)  # 1.x saved labels like "192 kbps (...)"
        if m and m.group(0) in n.QUALIDADES:
            self.qualidade = m.group(0)

        if c.get("afinacao") in n.AFINACOES:
            self.afinacao = c["afinacao"]
        if c.get("modo") in MODOS:
            self.var_modo.set(c["modo"])
        for chave, var in (("numerar", self.var_numerar), ("manter", self.var_manter),
                           ("usar_titulo", self.var_usar_titulo),
                           ("verificar_atualizacoes", self.var_verificar_versoes)):
            if isinstance(c.get(chave), bool):
                var.set(c[chave])
        if isinstance(c.get("nome_links"), str) and c["nome_links"].strip():
            self._nome_links = c["nome_links"]

    def _salvar_config(self):
        if self.var_modo.get() == n.MODO_LINKS:
            self._nome_links = self.var_nome.get()
        n.salvar_config({
            "idioma": i18n.get_language(),
            "pasta": self.var_pasta.get(), "formato": self.formato,
            "qualidade": self.qualidade, "modo": self.var_modo.get(),
            "numerar": self.var_numerar.get(), "manter": self.var_manter.get(),
            "usar_titulo": self.var_usar_titulo.get(), "nome_links": self._nome_links,
            "afinacao": self.afinacao, "verificar_atualizacoes": self.var_verificar_versoes.get(),
        })

    def _definir_icone(self):
        try:
            from icone_dados import PNG_B64
            self._img_icone = tk.PhotoImage(data="".join(PNG_B64.split()))
            self.iconphoto(True, self._img_icone)
        except (tk.TclError, ImportError):
            pass  # no icon is not a problem

    # ------------------------------------------------------------------
    # Interface (rebuilt from scratch when the language changes)
    # ------------------------------------------------------------------
    def _montar_interface(self):
        estilo = ttk.Style(self)
        if "clam" in estilo.theme_names() and sys.platform.startswith("linux"):
            estilo.theme_use("clam")
        estilo.configure("Titulo.TLabel", font=("TkDefaultFont", 18, "bold"), foreground="#d6336c")
        estilo.configure("Dica.TLabel", foreground="#666")
        estilo.configure("Acao.TButton", padding=(14, 6))

        raiz = self._raiz = ttk.Frame(self, padding=14)
        raiz.pack(fill="both", expand=True)
        raiz.columnconfigure(1, weight=1)

        # Header + language
        cab = ttk.Frame(raiz)
        cab.grid(row=0, column=0, columnspan=3, sticky="ew", pady=(0, 12))
        cab.columnconfigure(0, weight=1)
        ttk.Label(cab, text=f"♪ {APP_NAME}", style="Titulo.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(cab, text=t("app.subtitle"), style="Dica.TLabel").grid(row=1, column=0, sticky="w")
        frm_idioma = ttk.Frame(cab)
        frm_idioma.grid(row=0, column=1, rowspan=2, sticky="ne")
        ttk.Label(frm_idioma, text=t("app.language")).pack(side="left", padx=(0, 4))
        self.var_idioma.set(i18n.LANGUAGES[i18n.get_language()])
        self.cmb_idioma = ttk.Combobox(frm_idioma, textvariable=self.var_idioma, state="readonly",
                                       values=list(i18n.LANGUAGES.values()), width=11)
        self.cmb_idioma.pack(side="left")
        self.cmb_idioma.bind("<<ComboboxSelected>>", lambda e: self._trocar_idioma())

        # Mode
        ttk.Label(raiz, text=t("mode.label")).grid(row=1, column=0, sticky="w")
        frm_modo = ttk.Frame(raiz)
        frm_modo.grid(row=1, column=1, columnspan=2, sticky="w", padx=6, pady=(0, 10))
        self.radios_modo = []
        for modo in MODOS:
            rb = ttk.Radiobutton(frm_modo, text=t(f"mode.{_CHAVE_MODO[modo]}"), value=modo,
                                 variable=self.var_modo, command=self._aplicar_modo)
            rb.pack(side="left", padx=(0, 16))
            self.radios_modo.append(rb)

        # URL (one line) or links (multi-line box)
        ttk.Label(raiz, textvariable=self.var_rotulo_url).grid(row=2, column=0, sticky="nw", pady=(2, 0))
        self.ent_url = ttk.Entry(raiz, textvariable=self.var_url)
        self.ent_url.grid(row=2, column=1, sticky="ew", padx=6)

        self.frm_links = ttk.Frame(raiz)
        self.frm_links.grid(row=2, column=1, sticky="nsew", padx=6)
        self.frm_links.columnconfigure(0, weight=1)
        self.txt_links = tk.Text(self.frm_links, height=6, wrap="none", undo=True,
                                 font=("TkFixedFont", 9))
        self.txt_links.grid(row=0, column=0, sticky="nsew")
        self.txt_links.insert("1.0", self._texto_links_salvo)
        rol_links = ttk.Scrollbar(self.frm_links, command=self.txt_links.yview)
        rol_links.grid(row=0, column=1, sticky="ns")
        self.txt_links.configure(yscrollcommand=rol_links.set)
        self.txt_links.edit_modified(False)
        self.txt_links.bind("<<Modified>>", self._links_alterados)
        self.frm_links.grid_remove()

        frm_btn_url = ttk.Frame(raiz)
        frm_btn_url.grid(row=2, column=2, sticky="new")
        self.btn_colar = ttk.Button(frm_btn_url, text=t("form.paste"), command=self._colar)
        self.btn_colar.pack(fill="x")
        self.btn_limpar = ttk.Button(frm_btn_url, text=t("form.clear"), command=self._limpar_links)

        frm_dica = ttk.Frame(raiz)
        frm_dica.grid(row=3, column=1, columnspan=2, sticky="ew", padx=6, pady=(0, 8))
        ttk.Label(frm_dica, textvariable=self.var_dica_url, style="Dica.TLabel",
                  wraplength=520).pack(side="left")
        ttk.Label(frm_dica, textvariable=self.var_contagem).pack(side="right")

        # .zip name
        self.lbl_nome = ttk.Label(raiz, text=t("form.zip_name"))
        self.lbl_nome.grid(row=4, column=0, sticky="w")
        frm_nome = self.frm_nome = ttk.Frame(raiz)
        frm_nome.grid(row=4, column=1, columnspan=2, sticky="ew", padx=6, pady=(0, 8))
        frm_nome.columnconfigure(0, weight=1)
        self.chk_titulo = ttk.Checkbutton(
            frm_nome, text=t("form.use_title"), variable=self.var_usar_titulo,
            command=self._alternar_nome)
        self.chk_titulo.grid(row=0, column=0, columnspan=2, sticky="w")
        self.ent_nome = ttk.Entry(frm_nome, textvariable=self.var_nome)
        self.ent_nome.grid(row=1, column=0, sticky="ew", pady=(2, 0))
        ttk.Label(frm_nome, text=".zip").grid(row=1, column=1, padx=(4, 0), pady=(2, 0))

        # Folder
        ttk.Label(raiz, text=t("form.save_to")).grid(row=5, column=0, sticky="w")
        self.ent_pasta = ttk.Entry(raiz, textvariable=self.var_pasta)
        self.ent_pasta.grid(row=5, column=1, sticky="ew", padx=6)
        self.btn_procurar = ttk.Button(raiz, text=t("form.browse"), command=self._escolher_pasta)
        self.btn_procurar.grid(row=5, column=2, sticky="ew")

        # Options
        opcoes = ttk.LabelFrame(raiz, text=t("form.options"), padding=10)
        opcoes.grid(row=6, column=0, columnspan=3, sticky="ew", pady=10)
        ttk.Label(opcoes, text=t("form.format")).grid(row=0, column=0, sticky="w")
        self.var_formato.set(n.rotulo_formato(self.formato))
        self.cmb_formato = ttk.Combobox(opcoes, textvariable=self.var_formato, state="readonly",
                                        values=[n.rotulo_formato(k) for k in n.FORMATOS], width=24)
        self.cmb_formato.grid(row=0, column=1, sticky="w", padx=6)
        self.cmb_formato.bind("<<ComboboxSelected>>", lambda e: self._formato_escolhido())

        ttk.Label(opcoes, text=t("form.quality")).grid(row=0, column=2, sticky="w", padx=(16, 0))
        self.var_qualidade.set(n.rotulo_qualidade(self.qualidade))
        self.cmb_qualidade = ttk.Combobox(opcoes, textvariable=self.var_qualidade, state="readonly",
                                          values=[n.rotulo_qualidade(k) for k in n.QUALIDADES], width=26)
        self.cmb_qualidade.grid(row=0, column=3, sticky="w", padx=6)
        self.cmb_qualidade.bind("<<ComboboxSelected>>", lambda e: self._qualidade_escolhida())

        ttk.Label(opcoes, text=t("form.tuning")).grid(row=1, column=0, sticky="w", pady=(6, 0))
        self.var_afinacao.set(n.rotulo_afinacao(self.afinacao))
        self.cmb_afinacao = ttk.Combobox(opcoes, textvariable=self.var_afinacao, state="readonly",
                                         values=[n.rotulo_afinacao(h) for h in n.AFINACOES], width=24)
        self.cmb_afinacao.grid(row=1, column=1, sticky="w", padx=6, pady=(6, 0))
        self.cmb_afinacao.bind("<<ComboboxSelected>>", lambda e: self._afinacao_escolhida())
        ttk.Label(opcoes, text=t("form.tuning_hint"), style="Dica.TLabel", wraplength=300).grid(
            row=1, column=2, columnspan=2, sticky="w", padx=(16, 0), pady=(6, 0))

        self.chk_numerar = ttk.Checkbutton(opcoes, text=t("form.number"), variable=self.var_numerar)
        self.chk_numerar.grid(row=2, column=0, columnspan=4, sticky="w", pady=(8, 0))
        self.chk_manter = ttk.Checkbutton(opcoes, text=t("form.keep"), variable=self.var_manter)
        self.chk_manter.grid(row=3, column=0, columnspan=4, sticky="w")
        ttk.Checkbutton(opcoes, text=t("form.check_updates"), variable=self.var_verificar_versoes,
                        command=self._salvar_config).grid(row=4, column=0, columnspan=4, sticky="w")

        # Buttons
        botoes = ttk.Frame(raiz)
        botoes.grid(row=7, column=0, columnspan=3, sticky="ew")
        self.btn_baixar = ttk.Button(botoes, style="Acao.TButton", command=self._iniciar)
        self.btn_baixar.pack(side="left")
        self.btn_cancelar = ttk.Button(botoes, text=t("form.cancel"), command=self._cancelar,
                                       state="disabled")
        self.btn_cancelar.pack(side="left", padx=8)
        self.btn_abrir = ttk.Button(botoes, text=t("form.open_folder"), command=self._abrir_pasta)
        self.btn_abrir.pack(side="right")
        self.btn_atualizar = ttk.Button(botoes, text=t("form.update"), command=self._atualizar_ytdlp)
        self.btn_atualizar.pack(side="right", padx=8)

        # Progress
        prog = ttk.Frame(raiz)
        prog.grid(row=8, column=0, columnspan=3, sticky="ew", pady=(12, 0))
        prog.columnconfigure(0, weight=1)
        ttk.Label(prog, textvariable=self.var_status, wraplength=680).grid(
            row=0, column=0, columnspan=2, sticky="w")
        ttk.Label(prog, text=t("form.total")).grid(row=1, column=0, sticky="w", pady=(6, 0))
        ttk.Label(prog, textvariable=self.var_geral).grid(row=1, column=1, sticky="e", pady=(6, 0))
        self.bar_geral = ttk.Progressbar(prog, mode="determinate")
        self.bar_geral.grid(row=2, column=0, columnspan=2, sticky="ew")
        ttk.Label(prog, text=t("form.current")).grid(row=3, column=0, sticky="w", pady=(6, 0))
        ttk.Label(prog, textvariable=self.var_item).grid(row=3, column=1, sticky="e", pady=(6, 0))
        self.bar_item = ttk.Progressbar(prog, mode="determinate")
        self.bar_item.grid(row=4, column=0, columnspan=2, sticky="ew")

        # Log
        reg = ttk.LabelFrame(raiz, text=t("form.log"), padding=6)
        reg.grid(row=9, column=0, columnspan=3, sticky="nsew", pady=(12, 0))
        raiz.rowconfigure(9, weight=1)
        reg.rowconfigure(0, weight=1)
        reg.columnconfigure(0, weight=1)
        self.txt_log = tk.Text(reg, height=10, wrap="word", state="disabled",
                               font=("TkFixedFont", 9), relief="flat")
        self.txt_log.grid(row=0, column=0, sticky="nsew")
        rolagem = ttk.Scrollbar(reg, command=self.txt_log.yview)
        rolagem.grid(row=0, column=1, sticky="ns")
        self.txt_log.configure(yscrollcommand=rolagem.set)
        self.txt_log.tag_configure("ok", foreground="#1a7f37")
        self.txt_log.tag_configure("erro", foreground="#c62828")
        self.txt_log.tag_configure("aviso", foreground="#b26a00")
        self.txt_log.tag_configure("info", foreground="#333")
        for msg, nivel in self._log_linhas:  # replay after a language change
            self._inserir_log(msg, nivel)

        self._modo_atual = self.var_modo.get()
        self._aplicar_modo(inicial=True)
        self.bind("<Return>", self._enter)

    def _trocar_idioma(self):
        nome = self.var_idioma.get()
        codigo = next((c for c, nome_l in i18n.LANGUAGES.items() if nome_l == nome), i18n.DEFAULT)
        if codigo == i18n.get_language():
            return
        if self.thread and self.thread.is_alive():
            self.var_idioma.set(i18n.LANGUAGES[i18n.get_language()])
            messagebox.showinfo(APP_NAME, t("dlg.lang_busy"))
            return
        # Keep what the user typed, then rebuild every widget in the new language
        if self.var_modo.get() == n.MODO_LINKS:
            self._nome_links = self.var_nome.get()
        elif self.var_modo.get() == n.MODO_PLAYLIST and not self.var_usar_titulo.get():
            self._nome_digitado = self.var_nome.get()
        self._texto_links_salvo = self._texto_links().rstrip("\n")
        i18n.set_language(codigo)
        self._salvar_config()
        self._raiz.destroy()
        self._montar_interface()

    # ------------------------------------------------------------------
    # Mode switching
    # ------------------------------------------------------------------
    def _aplicar_modo(self, inicial: bool = False):
        anterior, modo = self._modo_atual, self.var_modo.get()

        # Remember the name typed in the previous mode
        if not inicial:
            if anterior == n.MODO_LINKS:
                self._nome_links = self.var_nome.get()
            elif anterior == n.MODO_PLAYLIST and not self.var_usar_titulo.get():
                self._nome_digitado = self.var_nome.get()
        self._modo_atual = modo

        self.var_rotulo_url.set(tm(modo, "url"))
        self.var_dica_url.set(tm(modo, "hint"))
        self.btn_baixar.configure(text=tm(modo, "button"))
        if not (self.thread and self.thread.is_alive()):
            self.var_status.set(tm(modo, "status"))

        if modo == n.MODO_LINKS:
            self.ent_url.grid_remove()
            self.frm_links.grid()
            self.btn_limpar.pack(fill="x", pady=(4, 0))
            self._atualizar_contagem()
            self.txt_links.focus_set()
        else:
            self.frm_links.grid_remove()
            self.btn_limpar.pack_forget()
            self.ent_url.grid()
            self.var_contagem.set("")
            self.ent_url.focus_set()

        if modo == n.MODO_INDIVIDUAL:
            self.lbl_nome.grid_remove()
            self.frm_nome.grid_remove()
        else:
            self.lbl_nome.grid()
            self.frm_nome.grid()
            if modo == n.MODO_PLAYLIST:
                self.chk_titulo.grid()
                if self.var_usar_titulo.get():
                    self.var_nome.set(t("form.use_title_hint"))
                    self.ent_nome.configure(state="disabled")
                else:
                    self.ent_nome.configure(state="normal")
                    self.var_nome.set(self._nome_digitado)
            else:
                self.chk_titulo.grid_remove()
                self.ent_nome.configure(state="normal")
                self.var_nome.set(self._nome_links)

        for w in (self.chk_numerar, self.chk_manter):
            if modo == n.MODO_INDIVIDUAL:
                w.grid_remove()
            else:
                w.grid()
        self._atualizar_qualidade()

    def _alternar_nome(self):
        """Ticked: the field is locked and shows a hint. Unticked: free to type."""
        if self.var_usar_titulo.get():
            if self.var_nome.get() and self.var_nome.get() not in _dicas_nome():
                self._nome_digitado = self.var_nome.get()
            self.var_nome.set(t("form.use_title_hint"))
            self.ent_nome.configure(state="disabled")
        else:
            self.ent_nome.configure(state="normal")
            self.var_nome.set(self._nome_digitado)
            self.ent_nome.focus_set()

    def _formato_escolhido(self):
        rotulo = self.var_formato.get()
        self.formato = next((k for k in n.FORMATOS if n.rotulo_formato(k) == rotulo), "mp3")
        self._atualizar_qualidade()

    def _qualidade_escolhida(self):
        rotulo = self.var_qualidade.get()
        self.qualidade = next((k for k in n.QUALIDADES if n.rotulo_qualidade(k) == rotulo),
                              n.QUALIDADE_PADRAO)

    def _afinacao_escolhida(self):
        rotulo = self.var_afinacao.get()
        self.afinacao = next((h for h in n.AFINACOES if n.rotulo_afinacao(h) == rotulo), n.AFINACAO_PADRAO)

    def _atualizar_qualidade(self):
        codec = n.FORMATOS[self.formato][0]
        self.cmb_qualidade.configure(state="readonly" if codec in ("mp3", "m4a", "opus") else "disabled")
        # Re-tuning needs the audio to be converted, so not for "original"
        self.cmb_afinacao.configure(state="readonly" if codec else "disabled")

    def _enter(self, evento):
        if evento.widget is self.txt_links:  # Enter adds a new line there
            return
        self._iniciar()

    def _texto_links(self) -> str:
        return self.txt_links.get("1.0", "end")

    def _links_alterados(self, _evento=None):
        if self.txt_links.edit_modified():
            self.txt_links.edit_modified(False)
            self._atualizar_contagem()

    def _atualizar_contagem(self):
        validos, invalidos = n.contar_links(self._texto_links())
        if not validos and not invalidos:
            self.var_contagem.set("")
        elif invalidos:
            self.var_contagem.set(t("form.links_count_bad", ok=validos, bad=invalidos))
        else:
            self.var_contagem.set(t("form.links_count", n=validos))

    def _limpar_links(self):
        self.txt_links.delete("1.0", "end")
        self._atualizar_contagem()

    # ------------------------------------------------------------------
    # Simple actions
    # ------------------------------------------------------------------
    def _colar(self):
        try:
            texto = self.clipboard_get().strip()
        except tk.TclError:
            texto = ""
        if not texto:
            messagebox.showinfo(APP_NAME, t("dlg.clipboard_empty"))
            return
        if self.var_modo.get() == n.MODO_LINKS:
            if self._texto_links().strip():
                self.txt_links.insert("end", "\n")
            self.txt_links.insert("end", texto)
            self.txt_links.see("end")
            self._atualizar_contagem()
        else:
            self.var_url.set(texto)

    def _escolher_pasta(self):
        inicial = self.var_pasta.get() if os.path.isdir(self.var_pasta.get()) else pasta_padrao()
        escolhida = filedialog.askdirectory(initialdir=inicial, title=t("form.where_to_save"))
        if escolhida:
            self.var_pasta.set(escolhida)

    def _abrir_pasta(self):
        pasta = self.var_pasta.get().strip()
        if not os.path.isdir(pasta):
            messagebox.showwarning(APP_NAME, t("dlg.folder_missing"))
            return
        try:
            if sys.platform.startswith("win"):
                os.startfile(pasta)  # type: ignore[attr-defined]
            elif sys.platform == "darwin":
                subprocess.Popen(["open", pasta])
            else:
                subprocess.Popen(["xdg-open", pasta])
        except OSError as e:
            messagebox.showerror(APP_NAME, t("dlg.folder_open_error", error=e))

    def _inserir_log(self, msg: str, nivel: str):
        self.txt_log.configure(state="normal")
        self.txt_log.insert("end", msg + "\n", nivel)
        self.txt_log.see("end")
        self.txt_log.configure(state="disabled")

    def log(self, msg: str, nivel: str = "info"):
        self._log_linhas.append((msg, nivel))
        del self._log_linhas[:-500]
        self._inserir_log(msg, nivel)

    def _verificar_dependencias(self):
        ok, versao = n.ytdlp_disponivel()
        if ok:
            origem = t("log.ytdlp_origin_update") if n.ytdlp_vem_da_atualizacao() else ""
            self.log(t("log.ytdlp_found", v=versao, origin=origem))
        else:
            self.log(t("log.ytdlp_missing"), "erro")
        if n.ffmpeg_disponivel():
            self.log(t("log.ffmpeg_found", path=n.localizar_ffmpeg()))
        else:
            self.log(t("log.ffmpeg_missing"), "aviso")
        deno = n.localizar_deno()
        if deno:
            self.log(t("log.deno_found", path=os.path.dirname(deno)))
        else:
            self.log(t("log.deno_missing"), "aviso")

    # ------------------------------------------------------------------
    # New TocaZip version (GitHub releases)
    # ------------------------------------------------------------------
    def _procurar_nova_versao(self):
        info = n.verificar_nova_versao(VERSION)
        if info:
            self.fila.put(("nova_versao", info))

    def _avisar_nova_versao(self, info: dict):
        self.log(t("log.app_update", v=info["versao"], url=info["url"]), "ok")
        notas = info["notas"].strip()
        if len(notas) > 600:
            notas = notas[:600].rsplit("\n", 1)[0] + "\n…"
        if messagebox.askyesno(t("dlg.app_update.title"),
                               t("dlg.app_update", v=info["versao"], atual=VERSION, notes=notas)):
            webbrowser.open(info["url"])

    # ------------------------------------------------------------------
    # yt-dlp update (stored in the program's atualizacoes/ folder)
    # ------------------------------------------------------------------
    def _atualizar_ytdlp(self):
        if self.thread and self.thread.is_alive():
            messagebox.showinfo(APP_NAME, t("dlg.wait_download"))
            return
        if not getattr(sys, "frozen", False):
            messagebox.showinfo(t("dlg.update.title"), t("dlg.update_dev"))
            return
        self.btn_atualizar.configure(state="disabled")
        self.btn_baixar.configure(state="disabled")
        self.var_status.set(t("st.checking_update"))
        f = self.fila
        ev = n.Eventos(log=lambda m, nivel="info": f.put(("log", m, nivel)))

        def trabalho():
            try:
                versao, mudou = n.atualizar_ytdlp(ev)
                f.put(("atualizacao", versao, mudou, None))
            except n.ErroValidacao as e:
                f.put(("atualizacao", "", False, str(e)))
            except Exception as e:  # noqa: BLE001
                f.put(("atualizacao", "", False, n.traduzir_erro(str(e))))

        threading.Thread(target=trabalho, daemon=True).start()

    def _fim_atualizacao(self, versao: str, mudou: bool, erro: str | None):
        self.btn_atualizar.configure(state="normal")
        self.btn_baixar.configure(state="normal")
        self.var_status.set(tm(self.var_modo.get(), "status"))
        if erro:
            self.log(t("log.update_failed", msg=erro), "erro")
            messagebox.showerror(t("dlg.update.title"), erro)
        elif mudou:
            self.log(t("log.update_restart", v=versao), "ok")
            if messagebox.askyesno(t("dlg.update.title"), t("dlg.update_done", v=versao)):
                self._ao_fechar()
        else:
            self.log(t("log.update_latest", v=versao), "ok")
            messagebox.showinfo(t("dlg.update.title"), t("dlg.update_latest", v=versao))

    # ------------------------------------------------------------------
    # Download flow
    # ------------------------------------------------------------------
    def _validar(self) -> n.Configuracao | None:
        ok, _ = n.ytdlp_disponivel()
        if not ok:
            messagebox.showerror(t("dlg.ytdlp_missing.title"), t("dlg.ytdlp_missing"))
            return None

        modo = self.var_modo.get()
        url, links = "", []
        try:
            if modo == n.MODO_PLAYLIST:
                url = n.validar_url(self.var_url.get())
            elif modo == n.MODO_INDIVIDUAL:
                url = n.validar_url_video(self.var_url.get())
            else:
                links = n.validar_links(self._texto_links())
        except n.ErroValidacao as e:
            titulo = t("dlg.invalid_links") if modo == n.MODO_LINKS else t("dlg.invalid_link")
            messagebox.showwarning(titulo, str(e))
            (self.txt_links if modo == n.MODO_LINKS else self.ent_url).focus_set()
            return None

        nome_zip = None  # None = the core uses the playlist title
        if modo == n.MODO_LINKS:
            try:
                nome_zip = n.validar_nome_zip(self.var_nome.get())
            except n.ErroValidacao as e:
                messagebox.showwarning(t("dlg.invalid_name"), str(e))
                self.ent_nome.focus_set()
                return None
        elif modo == n.MODO_PLAYLIST and not self.var_usar_titulo.get():
            try:
                nome_zip = n.validar_nome_zip(self.var_nome.get())
            except n.ErroValidacao as e:
                messagebox.showwarning(t("dlg.invalid_name"), f"{e}\n\n{t('dlg.invalid_name_tip')}")
                self.ent_nome.focus_set()
                return None
        try:
            pasta = n.validar_diretorio(self.var_pasta.get())
        except n.ErroValidacao as e:
            messagebox.showwarning(t("dlg.invalid_folder"), str(e))
            self.ent_pasta.focus_set()
            return None

        precisa_ffmpeg = n.FORMATOS[self.formato][2]
        if precisa_ffmpeg and not n.ffmpeg_disponivel():
            if messagebox.askyesno(t("dlg.no_ffmpeg.title"), t("dlg.no_ffmpeg", fmt=self.formato)):
                self.formato = "original"
                self.var_formato.set(n.rotulo_formato("original"))
                self._atualizar_qualidade()
            else:
                return None

        destino = os.path.join(pasta, nome_zip) if nome_zip else None
        if destino and os.path.exists(destino):
            if not messagebox.askyesno(t("dlg.exists.title"), t("dlg.exists", name=nome_zip)):
                return None

        manter = self.var_manter.get() and modo != n.MODO_INDIVIDUAL
        if nome_zip and manter and os.path.isfile(os.path.join(pasta, nome_zip[:-4])):
            messagebox.showwarning(APP_NAME, t("dlg.blocking_file", name=nome_zip[:-4]))
            return None

        livre = n.espaco_livre_mb(pasta)
        if livre < 200:
            if not messagebox.askyesno(t("dlg.low_space.title"), t("dlg.low_space", mb=f"{livre:.0f}")):
                return None

        return n.Configuracao(
            url=url, nome_zip=nome_zip, pasta_destino=pasta, formato=self.formato,
            qualidade=self.qualidade, numerar=self.var_numerar.get(), manter_arquivos=manter,
            modo=modo, links=links,
            afinacao=self.afinacao if n.FORMATOS[self.formato][0] else n.AFINACAO_PADRAO)

    def _iniciar(self):
        if self.thread and self.thread.is_alive():
            return
        cfg = self._validar()
        if not cfg:
            return
        self._salvar_config()

        self._modo_ocupado(True)
        self.bar_geral["value"] = 0
        self.bar_item["value"] = 0
        self.var_geral.set("")
        self.var_item.set("")
        self.log("─" * 50)
        fmt = n.rotulo_formato(cfg.formato)
        if cfg.afinacao != n.AFINACAO_PADRAO:
            fmt += f", A = {cfg.afinacao} Hz"
        if cfg.modo == n.MODO_INDIVIDUAL:
            self.log(t("log.start_single", fmt=fmt, folder=cfg.pasta_destino))
        else:
            nome = cfg.nome_zip or t("log.playlist_name_placeholder")
            self.log(t("log.start_zip", fmt=fmt, path=os.path.join(cfg.pasta_destino, nome)))

        f = self.fila
        eventos = n.Eventos(
            log=lambda m, nivel="info": f.put(("log", m, nivel)),
            progresso_geral=lambda a, tot: f.put(("geral", a, tot)),
            progresso_item=lambda p, txt: f.put(("item", p, txt)),
            status=lambda s: f.put(("status", s)),
        )
        self.baixador = n.Baixador(cfg, eventos)
        self.thread = threading.Thread(target=self._trabalho, daemon=True)
        self.thread.start()

    def _trabalho(self):
        try:
            resultado = self.baixador.executar()
            self.fila.put(("fim", resultado, None))
        except n.ErroValidacao as e:
            self.fila.put(("fim", None, str(e)))
        except Exception as e:  # noqa: BLE001
            self.fila.put(("fim", None, n.traduzir_erro(str(e))))

    def _cancelar(self):
        if self.baixador and self.thread and self.thread.is_alive():
            self.baixador.cancelar()
            self.btn_cancelar.configure(state="disabled")
            self.var_status.set(t("st.cancelling"))
            self.log(t("log.cancel_requested"), "aviso")

    def _modo_ocupado(self, ocupado: bool):
        estado = "disabled" if ocupado else "normal"
        self.cmb_afinacao.configure(state="disabled" if ocupado else "readonly")
        for w in (self.ent_url, self.ent_pasta, self.btn_baixar, self.chk_titulo, self.btn_colar,
                  self.btn_limpar, self.btn_atualizar, self.btn_procurar, *self.radios_modo):
            w.configure(state=estado)
        self.txt_links.configure(state=estado)
        self.cmb_idioma.configure(state="disabled" if ocupado else "readonly")
        travar_nome = ocupado or (self.var_modo.get() == n.MODO_PLAYLIST and self.var_usar_titulo.get())
        self.ent_nome.configure(state="disabled" if travar_nome else "normal")
        self.cmb_formato.configure(state="disabled" if ocupado else "readonly")
        if ocupado:
            self.cmb_qualidade.configure(state="disabled")
        else:
            self._atualizar_qualidade()
        self.btn_cancelar.configure(state="normal" if ocupado else "disabled")
        self.configure(cursor="watch" if ocupado else "")

    def _processar_fila(self):
        try:
            while True:
                tipo, *dados = self.fila.get_nowait()
                if tipo == "log":
                    self.log(dados[0], dados[1])
                elif tipo == "status":
                    self.var_status.set(dados[0])
                elif tipo == "geral":
                    feito, total = dados
                    self.bar_geral["maximum"] = max(total, 1)
                    self.bar_geral["value"] = feito
                    self.var_geral.set(f"{feito}/{total}")
                elif tipo == "item":
                    pct, texto = dados
                    self.bar_item["value"] = pct
                    self.var_item.set(texto)
                elif tipo == "fim":
                    self._finalizar(*dados)
                elif tipo == "atualizacao":
                    self._fim_atualizacao(*dados)
                elif tipo == "nova_versao":
                    self._avisar_nova_versao(dados[0])
        except queue.Empty:
            pass
        self.after(100, self._processar_fila)

    def _finalizar(self, res: n.Resultado | None, erro: str | None):
        self._modo_ocupado(False)
        self.bar_item["value"] = 0
        self.var_item.set("")

        if erro:
            self.var_status.set(t("st.failed"))
            self.log(t("log.error", msg=erro), "erro")
            messagebox.showerror(t("dlg.failed.title"), erro)
            return

        if res.cancelado:
            self.var_status.set(t("st.cancelled"))
            self.log(t("log.cancelled"), "aviso")
            return

        if res.arquivos:  # single song mode
            caminho = res.arquivos[0]
            self.var_status.set(t("st.done_single", name=os.path.basename(caminho)))
            self.log(t("log.file_saved", path=caminho), "ok")
            messagebox.showinfo(t("dlg.done.title"), t("dlg.done_single", path=caminho))
            return

        ok, falhas = len(res.baixadas), len(res.falhas)
        self.var_status.set(t("st.done_zip", ok=ok, total=res.total))
        self.log(t("log.file_created", path=res.caminho_zip), "ok")

        if falhas:
            lista = "\n".join(f"• {titulo[:60]} — {motivo}" for titulo, motivo in res.falhas[:8])
            extra = t("dlg.and_more", n=falhas - 8) if falhas > 8 else ""
            messagebox.showwarning(
                t("dlg.done_warnings.title"),
                t("dlg.done_partial", ok=ok, total=res.total, path=res.caminho_zip,
                  bad=falhas, list=lista, more=extra))
        else:
            messagebox.showinfo(t("dlg.done.title"), t("dlg.done_all", n=ok, path=res.caminho_zip))

    def _ao_fechar(self):
        if self.thread and self.thread.is_alive():
            if not messagebox.askyesno(APP_NAME, t("dlg.quit_running")):
                return
            self.baixador.cancelar()
            self.thread.join(timeout=5)
        self._salvar_config()
        self.destroy()


def main():
    App().mainloop()


if __name__ == "__main__":
    main()
