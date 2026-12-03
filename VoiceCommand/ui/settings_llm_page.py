"""
LLM 제공자 설정 페이지 위젯
"""
import logging
import threading
import uuid

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QLineEdit, QPushButton, QComboBox, QGroupBox,
    QScrollArea, QCheckBox, QDialog, QFormLayout, QDialogButtonBox,
    QMessageBox,
)
from PySide6.QtCore import QObject, Signal, Slot, Qt

from agent.api_key_validator import ValidationOutcome, validate_provider_key
from agent.provider_config import _PROVIDER_CONFIG
from core.config_manager import ConfigManager
from core.custom_llm_providers import (
    custom_api_key_name,
    get_custom_providers,
    normalize_custom_provider_settings,
)
from i18n.translator import _
from ui.theme import scrollbar_style, secondary_btn_style
from ui.common import create_muted_label

_log = logging.getLogger(__name__)

# ── 제공자 정의 ────────────────────────────────────────────────────────────────

def _llm_providers():
    # (표시 이름, data 키, settings 키, placeholder)
    return [
        (_("Groq"),                   "groq",       "groq_api_key",       _("https://console.groq.com 에서 무료 발급")),
        (_("OpenAI"),                 "openai",     "openai_api_key",     _("https://platform.openai.com/api-keys")),
        (_("Anthropic"),              "anthropic",  "anthropic_api_key",  _("https://console.anthropic.com")),
        (_("Mistral AI"),             "mistral",    "mistral_api_key",    _("https://console.mistral.ai")),
        (_("Google Gemini"),          "gemini",     "gemini_api_key",     _("https://aistudio.google.com/app/apikey")),
        (_("OpenRouter (멀티모델)"),   "openrouter",   "openrouter_api_key",  _("https://openrouter.ai/keys")),
        (_("NVIDIA NIM"),             "nvidia_nim",   "nvidia_nim_api_key",  _("https://build.nvidia.com 에서 nvapi- 키 발급")),
        (_("Ollama (로컬 LLM)"),      "ollama",       "",                    _("Ollama 설치 후 사용 가능 — API 키 불필요")),
    ]


# ── 사용자 지정 제공자 입력 ────────────────────────────────────────────────────

def _valid_custom_base_url(value: str) -> bool:
    key = "custom_" + "0" * 32
    candidate = {key: {"label": "validation", "base_url": value.strip(), "default_model": ""}}
    return key in get_custom_providers({"custom_llm_providers": candidate})


class _CustomProviderDialog(QDialog):
    def __init__(self, provider: dict | None = None, parent=None):
        super().__init__(parent)
        self.setWindowTitle(_("사용자 지정 제공자 설정"))
        self._provider = provider or {}

        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.label_input = QLineEdit(self._provider.get("label", ""))
        self.label_input.setPlaceholderText(_("예: My LLM"))
        self.base_url_input = QLineEdit(self._provider.get("base_url", ""))
        self.base_url_input.setPlaceholderText("https://example.com/v1")
        form.addRow(_("표시 이름"), self.label_input)
        form.addRow(_("기본 URL"), self.base_url_input)
        layout.addLayout(form)
        layout.addWidget(QLabel(_("API 키와 기본 모델은 제공자별 설정 목록에서 수정할 수 있습니다.")))

        self.error_label = QLabel("")
        self.error_label.setWordWrap(True)
        self.error_label.setStyleSheet("color: #e74c3c;")
        layout.addWidget(self.error_label)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Save).setText(_("저장"))
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText(_("취소"))
        buttons.accepted.connect(self._accept_if_valid)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _accept_if_valid(self):
        if not self.label_input.text().strip():
            self.error_label.setText(_("표시 이름을 입력하세요."))
            return
        if not _valid_custom_base_url(self.base_url_input.text()):
            self.error_label.setText(_("기본 URL은 사용자 정보, 쿼리 또는 프래그먼트가 없는 http 또는 https 주소여야 합니다."))
            return
        self.accept()

    def get_values(self) -> dict:
        return {
            "label": self.label_input.text().strip(),
            "base_url": self.base_url_input.text().strip(),
        }


# ── API 검증 작업 ──────────────────────────────────────────────────────────────

class _ValidationJob:
    """검증 요청 하나. 결과가 도착했을 때 최신 요청인지 확인하는 데 쓴다."""

    __slots__ = ("provider", "generation", "diagnostic")

    def __init__(self, provider: str, generation: int, diagnostic: bool):
        self.provider = provider
        self.generation = generation
        self.diagnostic = diagnostic


class _ValidationRelay(QObject):
    """데몬 스레드의 결과를 GUI 스레드로 넘긴다. 설정 창보다 오래 살아야 해서 모듈에 하나만 둔다."""

    finished = Signal(object, bool, str)  # (job, success, message)


_VALIDATION_RELAY: _ValidationRelay | None = None


def _validation_relay() -> _ValidationRelay:
    global _VALIDATION_RELAY
    if _VALIDATION_RELAY is None:
        _VALIDATION_RELAY = _ValidationRelay()
    return _VALIDATION_RELAY


def _safe_detail(detail: str, api_key: str) -> str:
    detail = (detail or "").replace("\r", " ").split("\n")[0].strip()
    if api_key:
        detail = detail.replace(api_key, "***")
    return detail[:100]


def _format_validation_outcome(
    outcome: ValidationOutcome,
    provider: str,
    custom: bool,
    api_key: str,
) -> tuple[bool, str]:
    if outcome.kind == "missing_model":
        return False, _("기본 모델을 입력하세요.")
    if outcome.kind == "ok":
        return True, _("✓ {model} 연결 성공").format(model=outcome.model)
    if custom:
        return False, _("연결에 실패했습니다. URL, 모델, API 키를 확인해 주세요.")
    if provider == "ollama":
        return False, _("✗ Ollama 서버에 연결할 수 없어요. Ollama 실행 여부를 확인하세요.")
    if outcome.kind == "invalid_key":
        return False, _("✗ API Key가 유효하지 않습니다. 키를 확인해 주세요.")
    if outcome.kind == "model_not_found":
        label = _PROVIDER_CONFIG.get(provider, {}).get("label", provider)
        return False, _(
            "✗ 모델 '{model}'을(를) {label}에서 찾을 수 없습니다. 모델명을 확인해 주세요."
        ).format(model=outcome.model, label=label)
    detail = _safe_detail(outcome.detail, api_key)
    return False, f"✗ {detail}" if detail else _("✗ 연결에 실패했습니다.")


def _validate_job(
    relay: _ValidationRelay,
    job: _ValidationJob,
    provider: str,
    api_key: str,
    model: str,
    *,
    base_url: str,
    custom: bool,
) -> None:
    """데몬 스레드 본체. 어떤 예외도 GUI로 새어 나가지 않게 한다."""
    _log.info("LLM 검증 시작: %s", provider)
    try:
        outcome = validate_provider_key(
            provider, api_key, model, base_url=base_url, custom=custom
        )
        success, message = _format_validation_outcome(outcome, provider, custom, api_key)
        _log.info("LLM 검증 완료: %s -> %s", provider, outcome.kind)
    except BaseException:
        _log.exception("LLM 검증 중 예기치 않은 오류: %s", provider)
        success, message = False, _("✗ 검증 중 오류가 발생했습니다.")
    try:
        relay.finished.emit(job, success, message)
    except RuntimeError:
        pass  # 앱 종료 중이면 결과를 버린다.


def _spawn_validation(
    job: _ValidationJob,
    provider: str,
    api_key: str,
    model: str,
    *,
    base_url: str = "",
    custom: bool = False,
) -> None:
    # 데몬 스레드라 요청 중에 앱을 끝내도 종료를 막거나 Qt 스레드 파괴로 죽지 않는다.
    threading.Thread(
        target=_validate_job,
        args=(_validation_relay(), job, provider, api_key, model),
        kwargs={"base_url": base_url, "custom": custom},
        name=f"LLMValidate-{provider}",
        daemon=True,
    ).start()


# ── LLM 설정 페이지 ────────────────────────────────────────────────────────────

class _LLMSettingsPage(QWidget):
    """LLM 제공자 설정 탭 위젯."""

    def __init__(self, settings: dict, parent=None):
        super().__init__(parent)
        self._settings = dict(settings)
        normalize_custom_provider_settings(self._settings)
        self._custom_providers = get_custom_providers(self._settings)
        self._original_custom_provider_ids = set(self._custom_providers)
        self._llm_key_inputs: dict[str, QLineEdit] = {}
        self._llm_model_inputs: dict[str, QLineEdit] = {}
        self._validate_labels: dict[str, QLabel] = {}
        self._validation_jobs: set[_ValidationJob] = set()
        self._validation_generation: dict[str, int] = {}
        self._diagnostic_validation_generation: dict[str, int] = {}
        self._diagnostic_status_provider: str | None = None
        self._role_provider_combos: dict[str, QComboBox] = {}
        self._provider_setting_widgets: dict[str, QWidget] = {}
        self._provider_title_labels: dict[str, QLabel] = {}
        self._custom_list_widgets: list[QWidget] = []
        self._orphaned_keys_button: QPushButton | None = None
        _validation_relay().finished.connect(self._on_validation_result)
        self._init_ui()

    def _provider_options(self):
        return _llm_providers() + [
            (provider.get("label", provider_id), provider_id, custom_api_key_name(provider_id), _("선택 사항"))
            for provider_id, provider in self._custom_providers.items()
        ]

    def _provider_config(self, provider: str) -> dict:
        if provider in self._custom_providers:
            return self._custom_providers[provider]
        from agent.llm_provider import _PROVIDER_CONFIG
        return _PROVIDER_CONFIG.get(provider, {})

    # ── UI 구성 ───────────────────────────────────────────────────────────────

    def _init_ui(self):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        scroll.setStyleSheet(scrollbar_style())

        container = QWidget()
        vbox = QVBoxLayout(container)
        vbox.setSpacing(15)

        # AI (LLM) 설정 그룹
        llm_group = QGroupBox(_("AI (LLM) 엔진 설정"))
        llm_vbox = QVBoxLayout(llm_group)

        llm_vbox.addWidget(QLabel(_("제공자 선택:")))
        self.llm_provider_combo = QComboBox()
        for label, data, _key, _ph in self._provider_options():
            self.llm_provider_combo.addItem(label, data)
        self._set_combo(self.llm_provider_combo, self._settings.get("llm_provider", "groq"))
        self.llm_provider_combo.currentIndexChanged.connect(self._on_llm_changed)
        llm_vbox.addWidget(self.llm_provider_combo)

        diagnostic_row = QHBoxLayout()
        self.llm_diagnostic_button = QPushButton(_("선택한 LLM 연결 확인"))
        self.llm_diagnostic_button.setStyleSheet(secondary_btn_style())
        self.llm_diagnostic_button.clicked.connect(self._validate_selected_provider)
        diagnostic_row.addWidget(self.llm_diagnostic_button)
        self.llm_diagnostic_status = QLabel("")
        self.llm_diagnostic_status.setWordWrap(True)
        diagnostic_row.addWidget(self.llm_diagnostic_status, 1)
        llm_vbox.addLayout(diagnostic_row)

        llm_vbox.addWidget(QLabel(_("모델 이름 (비워두면 기본값):")))
        self.llm_model_input = QLineEdit(self._settings.get("llm_model", ""))
        self.llm_model_input.setPlaceholderText(_("예: gpt-4o, llama-3.3-70b-versatile..."))
        llm_vbox.addWidget(self.llm_model_input)

        self.ollama_hint_label = create_muted_label(
            _("Ollama 사용 시 API 키는 필요 없습니다. 서버 주소는 기본적으로 ") +
            "http://localhost:11434/v1 " + _("를 사용합니다.")
        )
        llm_vbox.addWidget(self.ollama_hint_label)
        llm_vbox.addWidget(QLabel(_("Ollama 서버 주소:")))
        self.ollama_url_input = QLineEdit(self._settings.get("ollama_base_url", "http://localhost:11434/v1"))
        self.ollama_url_input.setPlaceholderText("http://localhost:11434/v1")
        llm_vbox.addWidget(self.ollama_url_input)

        self.llm_router_checkbox = QCheckBox(_("작업 유형별 자동 라우팅 사용"))
        self.llm_router_checkbox.setChecked(bool(self._settings.get("llm_router_enabled", True)))
        self.llm_router_checkbox.setToolTip(
            _("분석/계획과 실행/수정 요청을 구분해 역할별 제공자·모델 설정을 우선 사용합니다.")
        )
        llm_vbox.addWidget(self.llm_router_checkbox)
        self.fact_suggestions_checkbox = QCheckBox(
            _("사용자 발화에서 기억 제안 추출")
        )
        self.fact_suggestions_checkbox.setChecked(
            bool(self._settings.get("fact_extraction_suggestions_enabled", True))
        )
        llm_vbox.addWidget(self.fact_suggestions_checkbox)

        llm_vbox.addWidget(QLabel(_("플래너 제공자 (선택):")))
        self._role_provider_combos["llm_planner_provider"] = self._make_role_provider_combo(
            self._settings.get("llm_planner_provider", "")
        )
        llm_vbox.addWidget(self._role_provider_combos["llm_planner_provider"])

        llm_vbox.addWidget(QLabel(_("플래너 모델 (선택):")))
        self.llm_planner_model_input = QLineEdit(self._settings.get("llm_planner_model", ""))
        self.llm_planner_model_input.setPlaceholderText(_("비워두면 기본 모델과 동일"))
        llm_vbox.addWidget(self.llm_planner_model_input)

        llm_vbox.addWidget(QLabel(_("실행/수정 제공자 (선택):")))
        self._role_provider_combos["llm_execution_provider"] = self._make_role_provider_combo(
            self._settings.get("llm_execution_provider", "")
        )
        llm_vbox.addWidget(self._role_provider_combos["llm_execution_provider"])

        llm_vbox.addWidget(QLabel(_("실행/수정 모델 (선택):")))
        self.llm_execution_model_input = QLineEdit(self._settings.get("llm_execution_model", ""))
        self.llm_execution_model_input.setPlaceholderText(_("비워두면 기본 모델과 동일"))
        llm_vbox.addWidget(self.llm_execution_model_input)

        llm_vbox.addWidget(QLabel(_("기억 추출 제공자 (선택):")))
        self._role_provider_combos["llm_memory_extractor_provider"] = (
            self._make_role_provider_combo(
                self._settings.get("llm_memory_extractor_provider", "")
            )
        )
        llm_vbox.addWidget(
            self._role_provider_combos["llm_memory_extractor_provider"]
        )

        llm_vbox.addWidget(QLabel(_("기억 추출 모델 (선택):")))
        self.llm_memory_extractor_model_input = QLineEdit(
            self._settings.get("llm_memory_extractor_model", "")
        )
        self.llm_memory_extractor_model_input.setPlaceholderText(
            _("비워두면 실행 모델과 동일")
        )
        llm_vbox.addWidget(self.llm_memory_extractor_model_input)

        vbox.addWidget(llm_group)

        custom_group = QGroupBox(_("사용자 지정 OpenAI 호환 제공자"))
        custom_vbox = QVBoxLayout(custom_group)
        custom_vbox.addWidget(create_muted_label(
            _("OpenAI 호환 서버의 이름과 기본 URL을 등록합니다. API 키와 기본 모델은 아래에서 설정합니다.")
        ))
        self._custom_provider_list_layout = QVBoxLayout()
        custom_vbox.addLayout(self._custom_provider_list_layout)
        add_custom_btn = QPushButton(_("제공자 추가"))
        add_custom_btn.setStyleSheet(secondary_btn_style())
        add_custom_btn.clicked.connect(self._add_custom_provider)
        custom_vbox.addWidget(add_custom_btn)
        self._orphaned_keys_button = QPushButton("")
        self._orphaned_keys_button.setStyleSheet(secondary_btn_style())
        self._orphaned_keys_button.clicked.connect(self._confirm_delete_orphaned_custom_keys)
        custom_vbox.addWidget(self._orphaned_keys_button)
        self._refresh_custom_provider_list()
        vbox.addWidget(custom_group)

        # 제공자별 API Key 그룹
        api_group = QGroupBox(_("제공자별 API Key"))
        # 사용자 지정 제공자를 추가·삭제할 때 이 목록에 행을 넣고 뺀다.
        self._api_vbox = api_vbox = QVBoxLayout(api_group)
        api_vbox.addWidget(create_muted_label(
            _("사용할 제공자의 API Key와 모델명을 입력한 뒤 [검증]으로 연결을 확인하세요.")
        ))
        for label, data, key, placeholder in self._provider_options():
            self._add_provider_settings_row(api_vbox, label, data, key, placeholder)

        vbox.addWidget(api_group)
        vbox.addStretch()

        scroll.setWidget(container)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(scroll)

        self._on_llm_changed()

    def _add_provider_settings_row(self, layout, label: str, provider: str, key: str, placeholder: str):
        row = QWidget()
        row_vbox = QVBoxLayout(row)
        row_vbox.setContentsMargins(0, 8, 0, 4)
        title = QLabel(label)
        title.setTextFormat(Qt.TextFormat.PlainText)
        row_vbox.addWidget(title)

        key_row = QHBoxLayout()
        key_input = QLineEdit(self._settings.get(key, "") if key else "")
        key_input.setPlaceholderText(placeholder)
        key_input.setEchoMode(QLineEdit.EchoMode.Password)
        key_row.addWidget(key_input)
        validate_btn = QPushButton(_("검증"))
        validate_btn.setFixedWidth(54)
        validate_btn.setStyleSheet(secondary_btn_style())
        key_row.addWidget(validate_btn)
        row_vbox.addLayout(key_row)

        model_row = QHBoxLayout()
        config = self._provider_config(provider)
        if provider in self._custom_providers:
            prefilled_model = config.get("default_model", "")
        else:
            prefilled_model = self._get_model_for_provider(provider)
        model_input = QLineEdit(prefilled_model)
        model_input.setPlaceholderText(_("모델명 (기본: {model})").format(model=config.get("default_model", "")))
        model_row.addWidget(model_input)
        status = QLabel("")
        status.setWordWrap(True)
        status.setFixedWidth(220)
        model_row.addWidget(status)
        row_vbox.addLayout(model_row)
        layout.addWidget(row)

        self._provider_setting_widgets[provider] = row
        self._provider_title_labels[provider] = title
        self._llm_key_inputs[provider] = key_input
        self._llm_model_inputs[provider] = model_input
        self._validate_labels[provider] = status
        validate_btn.clicked.connect(lambda checked=False, p=provider: self._run_validation(p))

    def _refresh_custom_provider_list(self):
        orphaned_keys = ConfigManager.get_orphaned_custom_secret_keys()
        if self._orphaned_keys_button:
            self._orphaned_keys_button.setText(
                _("쓰지 않는 API 키 {count}개 삭제").format(count=len(orphaned_keys))
            )
            self._orphaned_keys_button.setVisible(bool(orphaned_keys))
        for widget in self._custom_list_widgets:
            self._custom_provider_list_layout.removeWidget(widget)
            widget.deleteLater()
        self._custom_list_widgets.clear()
        for provider_id, provider in self._custom_providers.items():
            row = QWidget()
            layout = QHBoxLayout(row)
            layout.setContentsMargins(0, 0, 0, 0)
            label = QLabel(provider.get("label", provider_id))
            label.setTextFormat(Qt.TextFormat.PlainText)
            layout.addWidget(label, 1)
            edit_btn = QPushButton(_("수정"))
            edit_btn.setStyleSheet(secondary_btn_style())
            edit_btn.setMinimumSize(64, 30)
            edit_btn.clicked.connect(lambda checked=False, p=provider_id: self._edit_custom_provider(p))
            layout.addWidget(edit_btn)
            delete_btn = QPushButton(_("삭제"))
            delete_btn.setStyleSheet(secondary_btn_style())
            delete_btn.setMinimumSize(64, 30)
            delete_btn.clicked.connect(lambda checked=False, p=provider_id: self._confirm_delete_custom_provider(p))
            layout.addWidget(delete_btn)
            self._custom_provider_list_layout.addWidget(row)
            self._custom_list_widgets.append(row)

    def _confirm_delete_orphaned_custom_keys(self):
        count = len(ConfigManager.get_orphaned_custom_secret_keys())
        if not count:
            self._refresh_custom_provider_list()
            return
        if QMessageBox.question(
            self,
            _("쓰지 않는 API 키 삭제"),
            _("쓰지 않는 API 키 {count}개를 삭제할까요? 삭제한 키는 되돌릴 수 없습니다.").format(count=count),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        ) == QMessageBox.StandardButton.Yes:
            ConfigManager.delete_orphaned_custom_secrets()
            self._refresh_custom_provider_list()

    def _add_custom_provider(self):
        dialog = _CustomProviderDialog(parent=self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        provider_id = f"custom_{uuid.uuid4().hex}"
        self._custom_providers[provider_id] = {**dialog.get_values(), "default_model": ""}
        self._add_provider_settings_row(
            self._api_vbox,
            self._custom_providers[provider_id]["label"],
            provider_id,
            custom_api_key_name(provider_id),
            _("API 키 (선택 사항)"),
        )
        self._refresh_custom_provider_list()
        self._refresh_provider_combos()

    def _edit_custom_provider(self, provider_id: str):
        provider = self._custom_providers.get(provider_id)
        if provider is None:
            return
        dialog = _CustomProviderDialog(provider, self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        self._invalidate_validation(provider_id)
        provider.update(dialog.get_values())
        title = self._provider_title_labels.get(provider_id)
        if title:
            title.setText(provider["label"])
        self._refresh_custom_provider_list()
        self._refresh_provider_combos()

    def _confirm_delete_custom_provider(self, provider_id: str):
        provider = self._custom_providers.get(provider_id)
        if provider is None:
            return
        if QMessageBox.question(
            self,
            _("제공자 삭제"),
            _("'{name}' 제공자를 삭제할까요? 저장된 API 키도 함께 삭제됩니다.").format(name=provider.get("label", provider_id)),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        ) == QMessageBox.StandardButton.Yes:
            self._remove_custom_provider(provider_id)

    def _remove_custom_provider(self, provider_id: str):
        if provider_id not in self._custom_providers:
            return
        self._invalidate_validation(provider_id)
        self._custom_providers.pop(provider_id)
        widget = self._provider_setting_widgets.pop(provider_id, None)
        if widget:
            self._api_vbox.removeWidget(widget)
            widget.deleteLater()
        self._provider_title_labels.pop(provider_id, None)
        self._llm_key_inputs.pop(provider_id, None)
        self._llm_model_inputs.pop(provider_id, None)
        self._validate_labels.pop(provider_id, None)

        if self.llm_provider_combo.currentData() == provider_id:
            self.llm_model_input.clear()
        for combo_key, combo in self._role_provider_combos.items():
            if combo.currentData() == provider_id:
                combo.setCurrentIndex(combo.findData(""))
                if combo_key == "llm_planner_provider":
                    self.llm_planner_model_input.clear()
                elif combo_key == "llm_execution_provider":
                    self.llm_execution_model_input.clear()
                else:
                    self.llm_memory_extractor_model_input.clear()
        self._refresh_custom_provider_list()
        self._refresh_provider_combos()

    def _refresh_provider_combos(self):
        main_provider = self.llm_provider_combo.currentData()
        role_providers = {key: combo.currentData() for key, combo in self._role_provider_combos.items()}
        combos = [(self.llm_provider_combo, main_provider, "groq")]
        combos.extend(
            (combo, role_providers[key], "")
            for key, combo in self._role_provider_combos.items()
        )
        options = self._provider_options()
        for combo, selected, fallback in combos:
            is_role = combo is not self.llm_provider_combo
            combo.blockSignals(True)
            combo.clear()
            if is_role:
                combo.addItem(_("(기본 제공자와 동일)"), "")
            for label, provider_id, _key, _placeholder in options:
                combo.addItem(label, provider_id)
            values = {combo.itemData(i) for i in range(combo.count())}
            self._set_combo(combo, selected if selected in values else fallback)
            combo.blockSignals(False)
        self._on_llm_changed()

    # ── 유틸리티 ──────────────────────────────────────────────────────────────

    def _make_role_provider_combo(self, current_value: str) -> QComboBox:
        combo = QComboBox()
        combo.addItem(_("(기본 제공자와 동일)"), "")
        for label, data, _key, _ph in self._provider_options():
            combo.addItem(label, data)
        self._set_combo(combo, current_value)
        return combo

    @staticmethod
    def _set_combo(combo: QComboBox, value: str):
        for i in range(combo.count()):
            if combo.itemData(i) == value:
                combo.setCurrentIndex(i)
                return

    def _get_model_for_provider(self, provider_key: str) -> str:
        s = self._settings
        if s.get("llm_provider") == provider_key:
            return s.get("llm_model", "")
        if s.get("llm_planner_provider") == provider_key:
            return s.get("llm_planner_model", "")
        if s.get("llm_execution_provider") == provider_key:
            return s.get("llm_execution_model", "")
        return ""

    def _on_llm_changed(self):
        provider = self.llm_provider_combo.currentData()
        is_ollama = provider == "ollama"
        self.ollama_hint_label.setVisible(is_ollama)
        self.ollama_url_input.setVisible(is_ollama)
        if (
            self._diagnostic_status_provider is not None
            and self._diagnostic_status_provider != provider
        ):
            self._diagnostic_status_provider = None
            self.llm_diagnostic_status.clear()

    def _validate_selected_provider(self):
        provider = self.llm_provider_combo.currentData()
        if provider:
            self._run_validation(provider, diagnostic=True)

    def _run_validation(self, provider: str, diagnostic: bool = False):
        if diagnostic:
            self._diagnostic_status_provider = provider
            generation = self._validation_generation.get(provider, 0) + 1
            self._validation_generation[provider] = generation
            self._diagnostic_validation_generation[provider] = generation
        api_key = self._llm_key_inputs[provider].text().strip()
        lbl = self._validate_labels[provider]
        custom = provider in self._custom_providers
        if provider != "ollama" and not custom and not api_key:
            message = _("⚠ API Key를 입력하세요.")
            lbl.setText(message)
            lbl.setStyleSheet("color: #e67e22;")
            if diagnostic:
                self.llm_diagnostic_status.setText(message)
                self.llm_diagnostic_status.setStyleSheet("color: #e67e22;")
            return
        if provider == "ollama":
            api_key = "ollama"

        model_input = self.llm_model_input if diagnostic else self._llm_model_inputs[provider]
        model = model_input.text().strip()
        if not model:
            if custom:
                message = _("기본 모델을 입력하세요.")
                lbl.setText(message)
                lbl.setStyleSheet("color: #e67e22;")
                if diagnostic:
                    self.llm_diagnostic_status.setText(message)
                    self.llm_diagnostic_status.setStyleSheet("color: #e67e22;")
                return
            model = self._provider_config(provider).get("default_model", "")
            lbl.setText(_("검증 중... (기본 모델: {model})").format(model=model))
        else:
            lbl.setText(_("검증 중..."))
        lbl.setStyleSheet("color: #888;")

        generation = self._validation_generation.get(provider, 0) + 1
        self._validation_generation[provider] = generation
        if diagnostic:
            self._diagnostic_validation_generation[provider] = generation
            self._diagnostic_status_provider = provider
            self.llm_diagnostic_status.setText(_("검증 중..."))
            self.llm_diagnostic_status.setStyleSheet("color: #888;")

        config = self._provider_config(provider)
        job = _ValidationJob(provider, generation, diagnostic)
        self._validation_jobs.add(job)
        _spawn_validation(
            job,
            provider,
            api_key,
            model,
            base_url=(
                self.ollama_url_input.text().strip()
                or "http://localhost:11434/v1"
                if provider == "ollama"
                else config.get("base_url", "") if custom else ""
            ),
            custom=custom,
        )

    def _invalidate_validation(self, provider: str):
        self._validation_generation[provider] = self._validation_generation.get(provider, 0) + 1

    @Slot(object, bool, str)
    def _on_validation_result(self, job: _ValidationJob, success: bool, message: str):
        # 다른 설정 창에서 시작한 검증 결과나, 창을 닫으며 버린 결과는 무시한다.
        if job not in self._validation_jobs:
            return
        self._validation_jobs.discard(job)
        self._on_validation_done(
            job.provider, success, message, job.generation, job.diagnostic
        )

    def _on_validation_done(
        self,
        provider: str,
        success: bool,
        message: str,
        generation: int | None = None,
        diagnostic: bool = False,
    ):
        if generation is not None and self._validation_generation.get(provider) != generation:
            return
        lbl = self._validate_labels.get(provider)
        if not lbl:
            return
        lbl.setText(message)
        lbl.setStyleSheet(f"color: {'#27ae60' if success else '#e74c3c'}; font-weight: bold;")
        if (
            diagnostic
            and self._diagnostic_status_provider == provider
            and self.llm_provider_combo.currentData() == provider
            and self._diagnostic_validation_generation.get(provider) == generation
        ):
            self.llm_diagnostic_status.setText(message)
            self.llm_diagnostic_status.setStyleSheet(
                f"color: {'#27ae60' if success else '#e74c3c'}; font-weight: bold;"
            )

    # ── 공개 인터페이스 ────────────────────────────────────────────────────────

    def _selected_main_model(self) -> str:
        """대화에 쓸 모델. 위 입력칸이 비어 있으면 선택한 제공자 행의 모델을 쓴다."""
        model = self.llm_model_input.text().strip()
        if model:
            return model
        provider = self.llm_provider_combo.currentData()
        row_input = self._llm_model_inputs.get(provider)
        return row_input.text().strip() if row_input else ""

    def get_values(self) -> dict:
        """현재 LLM 설정 값을 dict로 반환."""
        llm_keys = {}
        for _label, data, settings_key, _ph in _llm_providers():
            inp = self._llm_key_inputs.get(data)
            if inp and settings_key:
                llm_keys[settings_key] = inp.text().strip()

        custom_providers = {}
        for provider_id, provider in self._custom_providers.items():
            model_input = self._llm_model_inputs.get(provider_id)
            custom_providers[provider_id] = {
                "label": provider.get("label", provider_id),
                "base_url": provider.get("base_url", ""),
                "default_model": model_input.text().strip() if model_input else provider.get("default_model", ""),
            }
        for provider_id in self._original_custom_provider_ids | set(self._custom_providers):
            key = custom_api_key_name(provider_id)
            key_input = self._llm_key_inputs.get(provider_id)
            llm_keys[key] = key_input.text().strip() if key_input else ""

        return {
            "llm_provider": self.llm_provider_combo.currentData(),
            "llm_model": self._selected_main_model(),
            "llm_router_enabled": self.llm_router_checkbox.isChecked(),
            "fact_extraction_suggestions_enabled": self.fact_suggestions_checkbox.isChecked(),
            "llm_planner_provider": self._role_provider_combos["llm_planner_provider"].currentData(),
            "llm_planner_model": self.llm_planner_model_input.text().strip(),
            "llm_execution_provider": self._role_provider_combos["llm_execution_provider"].currentData(),
            "llm_execution_model": self.llm_execution_model_input.text().strip(),
            "llm_memory_extractor_provider": self._role_provider_combos[
                "llm_memory_extractor_provider"
            ].currentData(),
            "llm_memory_extractor_model": self.llm_memory_extractor_model_input.text().strip(),
            "ollama_base_url": self.ollama_url_input.text().strip() or "http://localhost:11434/v1",
            "custom_llm_providers": custom_providers,
            **llm_keys,
        }

    def cleanup_threads(self):
        """다이얼로그 닫힐 때 진행 중인 검증 결과를 버린다.

        검증은 데몬 스레드에서 돌기 때문에 창이 닫혀도 종료를 막지 않는다.
        세대 번호를 올려 늦게 도착한 결과가 화면을 건드리지 않게 한다.
        """
        for provider in self._validation_generation:
            self._validation_generation[provider] += 1
        self._validation_jobs.clear()
