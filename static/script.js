document.addEventListener('DOMContentLoaded', () => {
    const securityType = document.getElementById('security-type');
    const equityOptions = document.getElementById('equity-options');
    const optionsOptions = document.getElementById('options-options');
    const futuresOptions = document.getElementById('futures-options');
    const downloadForm = document.getElementById('download-form');
    const progressBar = document.getElementById('progress-bar');
    const progressText = document.getElementById('progress-text');
    const activityLog = document.getElementById('activity-log');

    securityType.addEventListener('change', () => {
        equityOptions.style.display = 'none';
        optionsOptions.style.display = 'none';
        futuresOptions.style.display = 'none';

        switch (securityType.value) {
            case 'equity':
                equityOptions.style.display = 'block';
                break;
            case 'options':
                optionsOptions.style.display = 'block';
                break;
            case 'futures':
                futuresOptions.style.display = 'block';
                break;
        }
    });

    downloadForm.addEventListener('submit', async (event) => {
        event.preventDefault();

        const dbExistsResponse = await fetch('/api/database-exists');
        const dbExistsData = await dbExistsResponse.json();

        let overwrite = false;
        if (dbExistsData.exists) {
            overwrite = confirm("A database from a previous run exists. Click OK to overwrite it, or Cancel to save the old one with a new name.");
        }

        const formData = new FormData(downloadForm);
        const data = {
            from_date: formData.get('from-date'),
            to_date: formData.get('to-date'),
            security_type: document.getElementById('security-type').value,
            overwrite: overwrite,
            equity_universe: document.getElementById('equity-universe').value,
            options_underlying: document.getElementById('options-underlying').value,
            options_atm: document.getElementById('options-atm').checked,
            options_otm: parseInt(document.getElementById('options-otm').value),
            options_itm: parseInt(document.getElementById('options-itm').value),
            futures_underlying: document.getElementById('futures-underlying').value,
            futures_expiry: document.getElementById('futures-expiry').value
        };

        logActivity('Starting download...');

        const eventSource = new EventSource('/download', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify(data)
        });

        eventSource.onmessage = (event) => {
            const [percentage, message] = event.data.split(':');
            updateProgress(parseInt(percentage));
            logActivity(message);
        };

        eventSource.onerror = (error) => {
            logActivity('Error during download.');
            eventSource.close();
        };
    });

    function updateProgress(percentage) {
        progressBar.style.width = `${percentage}%`;
        progressText.textContent = `${percentage}%`;
    }

    function logActivity(message) {
        const logEntry = document.createElement('div');
        logEntry.textContent = `[${new Date().toLocaleTimeString()}] ${message}`;
        activityLog.appendChild(logEntry);
        activityLog.scrollTop = activityLog.scrollHeight;
    }
});
