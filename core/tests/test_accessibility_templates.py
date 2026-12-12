"""Regression checks for accessible templates and design-system safeguards."""

from pathlib import Path

from django.template.loader import get_template

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def _read_project_file(relative_path: str) -> str:
    """Return UTF-8 source content for a project asset.

    Example:
        source = _read_project_file('templates/base.html')
    """
    return (PROJECT_ROOT / relative_path).read_text(encoding='utf-8')


def test_base_template_exposes_keyboard_navigation_landmarks() -> None:
    """Keep skip navigation and named navigation available to keyboard users."""
    source = _read_project_file('templates/base.html')

    assert 'class="skip-link" href="#main-content"' in source
    assert 'aria-label="Navegação principal"' in source
    assert 'aria-label="Abrir menu de navegação"' in source


def test_base_template_announces_toasts_and_names_close_action() -> None:
    """Ensure transient feedback is announced and can be dismissed accessibly."""
    source = _read_project_file('templates/base.html')

    assert 'aria-live="polite"' in source
    assert "closeBtn.setAttribute('aria-label', 'Fechar notificação')" in source


def test_design_system_provides_focus_motion_and_touch_guards() -> None:
    """Prevent regressions in focus visibility, motion reduction, and touch targets."""
    source = _read_project_file('static/css/accessibility.css')

    assert ':focus-visible' in source
    assert 'prefers-reduced-motion: reduce' in source
    assert '.btn-remove' in source
    assert 'width: 44px;' in source


def test_base_template_compiles_with_django() -> None:
    """Keep base template syntax valid before a browser renders navigation.

    Example:
        template = get_template('base.html')
    """
    assert get_template('base.html')


def test_service_order_completion_uses_an_accessible_confirmation_modal() -> None:
    """Evita que a baixa de estoque dependa da confirmacao nativa do navegador."""
    source = _read_project_file('templates/services/service_order_detail.html')

    assert 'showCompletionModal' in source
    assert 'role="dialog"' in source
    assert 'aria-modal="true"' in source
    assert 'x-ref="completionDialog"' in source
    assert 'form="completion-order-form"' in source
    assert 'onclick="return confirm(\'Concluir a manutenção' not in source
    assert get_template('services/service_order_detail.html')


def test_list_filters_have_programmatic_labels() -> None:
    """Campos de busca e filtro sem rotulo eram anunciados so pelo placeholder."""
    expectations = {
        'templates/customers/customer_list.html': 'customer-search',
        'templates/services/service_order_list.html': 'order-search',
        'templates/stock/stock_list.html': 'stock-warehouse',
    }
    for relative_path, field_id in expectations.items():
        source = _read_project_file(relative_path)
        assert f'for="{field_id}"' in source, relative_path
        assert f'id="{field_id}"' in source, relative_path


def test_service_order_form_labels_target_their_fields() -> None:
    """Rotulos soltos do checklist e dos itens nao nomeavam os campos da OS."""
    source = _read_project_file('templates/services/service_order_detail.html')

    for field in ('frame_condition', 'suspension_condition', 'observations'):
        assert f'for="{{{{ checklist_form.{field}.id_for_label }}}}"' in source
    for field in ('product', 'quantity', 'unit_price'):
        assert f'for="{{{{ item_form.{field}.id_for_label }}}}"' in source


def test_checklist_toggle_reports_its_expanded_state() -> None:
    """O botao Editar Inspecao mostrava e escondia o formulario sem aria-expanded."""
    source = _read_project_file('templates/services/service_order_detail.html')

    assert 'aria-controls="checklist-form-box"' in source
    assert "this.setAttribute('aria-expanded', String(open))" in source


def test_non_submit_buttons_declare_button_type() -> None:
    """Botoes de imprimir e recarregar nao devem enviar formularios por acidente."""
    success = _read_project_file('templates/sales/partials/sale_success.html')
    receipt = _read_project_file('templates/services/service_order_receipt.html')

    assert '<button class="btn' not in success
    assert '<button onclick=' not in receipt


def test_templates_use_typographic_ellipsis() -> None:
    """Placeholders e estados de carregamento usam reticencias tipograficas."""
    for template in (PROJECT_ROOT / 'templates').rglob('*.html'):
        assert '...' not in template.read_text(encoding='utf-8'), template.name


def test_form_fields_keep_a_visible_focus_ring() -> None:
    """`.form-group input:focus` zerava o outline com especificidade maior."""
    source = _read_project_file('static/css/accessibility.css')

    assert '.form-group input:focus-visible' in source
    assert '.form-control:focus-visible' in source


def test_light_theme_overrides_failing_contrast_tokens() -> None:
    """Tokens do tema escuro reprovavam o contraste minimo no fundo claro."""
    source = _read_project_file('static/css/accessibility.css')

    assert '--color-text-muted: #45455c;' in source
    assert '--color-success: #146c43;' in source
    assert '.light .form-group input' in source
    assert '.light body' in source
    assert '.light .header' in source


def test_mobile_layout_drops_the_collapsed_sidebar_offset() -> None:
    """`.sidebar-collapsed .main-content` mantinha 80 px de margem em 320 px (reflow 1.4.10)."""
    source = _read_project_file('static/css/accessibility.css')

    assert '.sidebar-collapsed .main-content' in source


def test_styles_avoid_transition_all_and_elastic_easing() -> None:
    """`transition: all` anima propriedades de layout; overshoot distrai em avisos."""
    source = _read_project_file('static/css/styles.css')

    assert 'transition: all' not in source
    assert 'cubic-bezier(0.68, -0.55' not in source
