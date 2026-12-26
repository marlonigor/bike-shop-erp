/* Comportamento comum das telas: avisos, confirmacao e selects com busca. */
(function () {
    'use strict';

    function showToast(message, type) {
        document.body.dispatchEvent(new CustomEvent('showToast', { detail: { message: message, type: type } }));
    }

    /* ---------- Erros do HTMX ----------
       Sem isto, uma resposta 400 nao muda nada na tela e a pessoa acha que o botao falhou. */
    document.addEventListener('htmx:responseError', function (event) {
        const xhr = event.detail.xhr;
        const alreadyShown = /showToast/.test(xhr.getResponseHeader('HX-Trigger') || '');
        if (alreadyShown || event.target.closest('[data-inline-error]')) return;

        const isPlainText = (xhr.getResponseHeader('Content-Type') || '').startsWith('text/plain');
        showToast(isPlainText ? xhr.responseText : 'Não foi possível concluir. Tente de novo.', 'error');
    });

    document.addEventListener('htmx:sendError', function () {
        showToast('Sem conexão com o servidor. Confira a rede e tente de novo.', 'error');
    });

    /* ---------- Confirmacao ----------
       Um unico <dialog> atende hx-confirm e formularios com data-confirm. */
    function askConfirmation(message, source) {
        const dialog = document.getElementById('confirm-dialog');
        const accept = dialog.querySelector('[data-confirm-accept]');
        dialog.querySelector('[data-confirm-message]').textContent = message;
        accept.textContent = source.dataset.confirmLabel || 'Confirmar';
        accept.className = 'btn ' + (source.dataset.confirmTone === 'primary' ? 'btn-primary' : 'btn-danger');
        dialog.returnValue = '';
        dialog.showModal();

        return new Promise(function (resolve) {
            dialog.addEventListener('close', function () {
                resolve(dialog.returnValue === 'accept');
            }, { once: true });
        });
    }

    document.addEventListener('htmx:confirm', function (event) {
        const message = event.detail.elt.getAttribute('hx-confirm');
        if (!message) return;
        event.preventDefault();
        askConfirmation(message, event.detail.elt).then(function (accepted) {
            if (accepted) event.detail.issueRequest(true);
        });
    });

    document.addEventListener('submit', function (event) {
        const form = event.target;
        if (!form.dataset.confirm) return;
        event.preventDefault();
        askConfirmation(form.dataset.confirm, form).then(function (accepted) {
            if (accepted) form.submit();
        });
    });

    /* ---------- Select com busca ----------
       O <select> continua no formulario e guarda o valor. O campo de texto filtra as opcoes
       lidas dele a cada abertura, entao opcoes inseridas depois tambem aparecem. */
    const MAX_VISIBLE_OPTIONS = 50;
    let comboboxCount = 0;

    function normalize(text) {
        return text.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
    }

    function enhanceSelect(select) {
        if (select.dataset.comboboxReady) return;
        select.dataset.comboboxReady = 'true';

        const listId = 'combobox-list-' + (++comboboxCount);
        const wrapper = document.createElement('div');
        wrapper.className = 'combobox';
        const input = document.createElement('input');
        input.type = 'text';
        input.className = 'form-control';
        input.autocomplete = 'off';
        input.setAttribute('role', 'combobox');
        input.setAttribute('aria-autocomplete', 'list');
        input.setAttribute('aria-expanded', 'false');
        input.setAttribute('aria-controls', listId);
        const list = document.createElement('ul');
        list.id = listId;
        list.className = 'combobox-list';
        list.setAttribute('role', 'listbox');
        list.hidden = true;

        const label = select.labels && select.labels[0];
        if (label) {
            label.id = label.id || listId + '-label';
            input.setAttribute('aria-labelledby', label.id);
            list.setAttribute('aria-labelledby', label.id);
        }

        select.before(wrapper);
        wrapper.append(input, list, select);
        select.classList.add('combobox-source');
        select.tabIndex = -1;
        select.setAttribute('aria-hidden', 'true');

        let activeIndex = -1;

        function selectedLabel() {
            const option = select.options[select.selectedIndex];
            return option && option.value ? option.text.trim() : '';
        }

        function syncInput() {
            const empty = Array.from(select.options).find(function (option) { return !option.value; });
            input.placeholder = empty ? empty.text.trim() : 'Digite para buscar';
            input.value = selectedLabel();
        }

        function setActive(index) {
            const items = list.querySelectorAll('[role="option"]');
            activeIndex = items.length ? (index + items.length) % items.length : -1;
            items.forEach(function (item, position) {
                item.classList.toggle('is-active', position === activeIndex);
            });
            if (activeIndex >= 0) {
                input.setAttribute('aria-activedescendant', items[activeIndex].id);
                items[activeIndex].scrollIntoView({ block: 'nearest' });
            } else {
                input.removeAttribute('aria-activedescendant');
            }
        }

        function close() {
            list.hidden = true;
            input.setAttribute('aria-expanded', 'false');
            input.removeAttribute('aria-activedescendant');
            activeIndex = -1;
        }

        function choose(value) {
            select.value = value;
            select.dispatchEvent(new Event('change', { bubbles: true }));
            close();
        }

        function open(term) {
            const words = normalize(term).split(/\s+/).filter(Boolean);
            const matches = Array.from(select.options).filter(function (option) {
                const text = normalize(option.text);
                return option.value && words.every(function (word) { return text.includes(word); });
            });

            list.replaceChildren();
            matches.slice(0, MAX_VISIBLE_OPTIONS).forEach(function (option, position) {
                const item = document.createElement('li');
                item.id = listId + '-' + position;
                item.setAttribute('role', 'option');
                item.setAttribute('aria-selected', String(option.selected));
                item.dataset.value = option.value;
                item.textContent = option.text.trim();
                list.append(item);
            });
            if (matches.length !== list.children.length || !matches.length) {
                const hint = document.createElement('li');
                hint.className = 'combobox-hint';
                hint.setAttribute('role', 'presentation');
                hint.textContent = matches.length
                    ? 'Mais ' + (matches.length - MAX_VISIBLE_OPTIONS) + '. Digite para filtrar.'
                    : 'Nada encontrado.';
                list.append(hint);
            }
            list.hidden = false;
            input.setAttribute('aria-expanded', 'true');
            setActive(words.length && matches.length ? 0 : -1);
        }

        input.addEventListener('focus', function () { input.select(); });
        input.addEventListener('click', function () { if (list.hidden) open(''); });
        input.addEventListener('input', function () { open(input.value); });
        input.addEventListener('blur', function () {
            // Apagar o texto limpa a escolha. Texto pela metade volta ao valor salvo.
            if (!input.value.trim() && select.value && select.querySelector('option[value=""]')) choose('');
            close();
            syncInput();
        });
        input.addEventListener('keydown', function (event) {
            if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
                event.preventDefault();
                if (list.hidden) open('');
                setActive(activeIndex + (event.key === 'ArrowDown' ? 1 : -1));
            } else if (event.key === 'Enter' && !list.hidden) {
                event.preventDefault();
                const item = list.querySelector('.is-active');
                if (item) choose(item.dataset.value);
            } else if (event.key === 'Escape' && !list.hidden) {
                event.stopPropagation();
                close();
                syncInput();
            }
        });
        // mousedown evita que o blur feche a lista antes do clique.
        list.addEventListener('mousedown', function (event) { event.preventDefault(); });
        list.addEventListener('click', function (event) {
            const item = event.target.closest('[role="option"]');
            if (item) choose(item.dataset.value);
        });

        select.addEventListener('change', syncInput);
        select.addEventListener('focus', function () { input.focus(); });
        if (select.form) {
            select.form.addEventListener('reset', function () { setTimeout(syncInput); });
        }
        syncInput();
    }

    document.addEventListener('DOMContentLoaded', function () {
        document.querySelectorAll('select.select2').forEach(enhanceSelect);
    });
})();
