let sessionKey = null;
let columns = [];

// Fields where "As desired" is allowed
const asDesiredTest = ['Cond_bopd', 'water_bwpd', 'O+C_bopd'];
const asDesiredAlloc = ['MCond_m3', 'MCond_T', 'Mo+c_m3', 'Cluster', 'Field', 'SBHP'];

function fillSelect(selectId, allowAsDesired) {
    const sel = document.getElementById(selectId);
    sel.innerHTML = '';

    // Placeholder option
    const optEmpty = document.createElement('option');
    optEmpty.value = '';
    optEmpty.textContent = '-- Select --';
    sel.appendChild(optEmpty);

    if (allowAsDesired) {
        const optAsDesired = document.createElement('option');
        optAsDesired.value = 'As desired';
        optAsDesired.textContent = 'As desired';
        sel.appendChild(optAsDesired);
    }

    columns.forEach(c => {
        const opt = document.createElement('option');
        opt.value = c;
        opt.textContent = c;
        sel.appendChild(opt);
    });
}

document.getElementById('uploadForm').addEventListener('submit', async (e) => {
    e.preventDefault();
    const fileInput = document.getElementById('fileInput');
    if (!fileInput.files.length) {
        alert('Please select an Excel file.');
        return;
    }

    const formData = new FormData();
    formData.append('file', fileInput.files[0]);

    const res = await fetch('/upload', {
        method: 'POST',
        body: formData
    });
    const data = await res.json();

    if (data.error) {
        alert(data.error);
        return;
    }

    sessionKey = data.key;
    columns = data.columns;

    document.getElementById('mappingSection').classList.remove('hidden');

    const testFields = [
        'UniqueID', 'FTHP_Ksc', 'oil_bopd', 'Cond_bopd',
        'water_bwpd', 'formgas_scmd', 'totalgas_scmd',
        'GIP_ksc', 'choke', 'liq_blpd', 'O+C_bopd'
    ];

    testFields.forEach(f => {
        const allow = asDesiredTest.includes(f);
        fillSelect('test_' + f, allow);
    });

    const allocFields = [
        'UniqueID', 'Cluster', 'Field', 'Platform',
        'Year', 'Halfyear', 'Quarter', 'Fdays',
        'FBHP', 'SBHP', 'Mgas_M3', 'MCond_m3',
        'MCond_T', 'Moil_m3', 'Moil_T', 'Mwater_m3',
        'Mliq_m3', 'Mo+c_m3'
    ];

    allocFields.forEach(f => {
        const allow = asDesiredAlloc.includes(f);
        fillSelect('alloc_' + f, allow);
    });
});

document.getElementById('generateBtn').addEventListener('click', async () => {
    if (!sessionKey) {
        alert('Upload a file first.');
        return;
    }

    const testDate = document.getElementById('testDate').value.trim();
    const allocDate = document.getElementById('allocDate').value.trim();

    if (!testDate || !allocDate) {
        alert('Please fill Test Date and Allocation Date.');
        return;
    }

    const mapping = { test: {}, alloc: {} };

    const testFields = [
        'UniqueID', 'FTHP_Ksc', 'oil_bopd', 'Cond_bopd',
        'water_bwpd', 'formgas_scmd', 'totalgas_scmd',
        'GIP_ksc', 'choke', 'liq_blpd', 'O+C_bopd'
    ];
    testFields.forEach(f => {
        const value = document.getElementById('test_' + f).value;
        mapping.test[f] = value;
    });

    const allocFields = [
        'UniqueID', 'Cluster', 'Field', 'Platform',
        'Year', 'Halfyear', 'Quarter', 'Fdays',
        'FBHP', 'SBHP', 'Mgas_M3', 'MCond_m3',
        'MCond_T', 'Moil_m3', 'Moil_T', 'Mwater_m3',
        'Mliq_m3', 'Mo+c_m3'
    ];
    allocFields.forEach(f => {
        const value = document.getElementById('alloc_' + f).value;
        mapping.alloc[f] = value;
    });

    // Basic client-side validation:
    // For fields that do NOT allow As desired, require a real column
    function validateRequired(fields, allowedAsDesiredSet, prefix) {
        for (const f of fields) {
            const value = mapping[prefix][f];
            const allows = allowedAsDesiredSet.includes(f);
            if (!allows) {
                if (!value) {
                    alert(`Please select a column for ${prefix === 'test' ? 'Test' : 'Allocation'}: ${f}`);
                    return false;
                }
                if (value === 'As desired') {
                    alert(`"As desired" is not allowed for ${prefix === 'test' ? 'Test' : 'Allocation'}: ${f}`);
                    return false;
                }
            }
        }
        return true;
    }

    if (!validateRequired(testFields, asDesiredTest, 'test')) return;
    if (!validateRequired(allocFields, asDesiredAlloc, 'alloc')) return;

    const payload = {
        key: sessionKey,
        test_date: testDate,
        alloc_date: allocDate,
        mapping
    };

    const res = await fetch('/generate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
    });

    if (!res.ok) {
        let errText = 'Error generating file';
        try {
            const err = await res.json();
            if (err.error) errText = err.error;
        } catch (_) {}
        alert(errText);
        return;
    }

    const blob = await res.blob();
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'result.xlsx';
    document.body.appendChild(a);
    a.click();
    a.remove();
    window.URL.revokeObjectURL(url);
});
