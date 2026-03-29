function globalRequestDecryption(recordId) {
    const btn = document.getElementById('decrypt-btn');
    btn.disabled = true;
    btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Decrypting...';

    fetch(`/api/decrypt/${recordId}`, {
        method: 'POST'
    })
        .then(response => response.json())
        .then(data => {
            if (data.status === 'success') {
                showDecryptedData(data.data);
            } else {
                alert('Decryption Failed');
                btn.disabled = false;
                btn.innerHTML = '<i class="fas fa-key"></i> Decrypt for 5 Minutes';
            }
        })
        .catch(err => {
            console.error(err);
            alert("System Error: " + err);
            btn.disabled = false;
            btn.innerHTML = '<i class="fas fa-redo"></i> Retry Decryption';
            btn.className = "btn btn-danger";
        });
}

let timerInterval;

function showDecryptedData(data) {
    document.getElementById('locked-view').style.display = 'none';
    document.getElementById('decrypted-view').style.display = 'block';

    document.getElementById('data-diagnosis').innerText = data.diagnosis;
    document.getElementById('data-prescription').innerText = data.prescription;
    document.getElementById('data-lab').innerText = data.lab_reports;
    document.getElementById('data-notes').innerText = data.treatment_notes;

    startTimer(300); // 5 minutes = 300 seconds
}

function startTimer(duration) {
    let timer = duration, minutes, seconds;
    const display = document.getElementById('timer');

    clearInterval(timerInterval);
    timerInterval = setInterval(function () {
        minutes = parseInt(timer / 60, 10);
        seconds = parseInt(timer % 60, 10);

        minutes = minutes < 10 ? "0" + minutes : minutes;
        seconds = seconds < 10 ? "0" + seconds : seconds;

        display.textContent = minutes + ":" + seconds;

        if (--timer < 0) {
            lockData();
        }
    }, 1000);
}

function lockData() {
    clearInterval(timerInterval);
    document.getElementById('locked-view').style.display = 'flex';
    document.getElementById('decrypted-view').style.display = 'none';

    // Clear DOM data
    document.getElementById('data-diagnosis').innerText = '';
    document.getElementById('data-prescription').innerText = '';
    document.getElementById('data-lab').innerText = '';
    document.getElementById('data-notes').innerText = '';

    const btn = document.getElementById('decrypt-btn');
    btn.disabled = false;
    btn.innerHTML = '<i class="fas fa-key"></i> Decrypt for 5 Minutes';
}
