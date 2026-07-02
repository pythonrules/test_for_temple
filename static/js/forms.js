(function () {
  function setFeedback(el, kind, message) {
    el.className = 'form-feedback ' + kind;
    el.textContent = message;
  }

  function showThankYou(form) {
    var shell = form.closest('.form-shell');
    if (!shell) return false;
    shell.innerHTML =
      '<div class="thank-you">' +
        '<div class="ty-check">' +
          '<svg viewBox="0 0 24 24" fill="none"><path d="M5 13l4 4L19 7" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/></svg>' +
        '</div>' +
        '<h1>Thank You!</h1>' +
        '<p>Your request will be processed shortly and you should receive an email in the next 24 hours.</p>' +
        '<a href="/" class="btn btn-maroon">Return to Home</a>' +
      '</div>';
    window.scrollTo({ top: 0, behavior: 'smooth' });
    return true;
  }

  function handleForm(formId, endpoint, buildPayload) {
    var form = document.getElementById(formId);
    if (!form) return;
    var feedback = form.querySelector('.form-feedback');
    var submitBtn = form.querySelector('button[type="submit"]');

    form.addEventListener('submit', function (e) {
      e.preventDefault();

      var payload = buildPayload(form);
      if (payload === null) return; // client-side validation stopped submission

      form.classList.add('is-loading');
      if (submitBtn) submitBtn.disabled = true;
      setFeedback(feedback, 'loading', 'Submitting…');

      var csrfInput = form.querySelector('input[name="csrfmiddlewaretoken"]');

      fetch(endpoint, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'X-CSRFToken': csrfInput ? csrfInput.value : '',
        },
        body: JSON.stringify(payload),
      })
        .then(function (res) {
          return res.json().then(function (data) { return { status: res.status, data: data }; });
        })
        .then(function (result) {
          form.classList.remove('is-loading');
          if (submitBtn) submitBtn.disabled = false;
          if (result.data && result.data.ok) {
            if (!showThankYou(form)) {
              // fallback if the form is not inside a .form-shell
              setFeedback(feedback, 'success', result.data.message);
              form.reset();
              form.querySelectorAll('.amount-chip, .option-card').forEach(function (el) {
                el.querySelectorAll('input').forEach(function (i) { i.checked = false; });
              });
            }
          } else {
            setFeedback(feedback, 'error', (result.data && result.data.error) || 'Something went wrong. Please try again.');
          }
        })
        .catch(function () {
          form.classList.remove('is-loading');
          if (submitBtn) submitBtn.disabled = false;
          setFeedback(feedback, 'error', 'Network error. Please check your connection and try again.');
        });
    });
  }

  window.TempleForms = { handleForm: handleForm };
})();
