document.addEventListener('DOMContentLoaded', () => {
    fetch('/api/dashboard/charts')
        .then(response => {
            if (!response.ok) {
                throw new Error('Network response error fetching chart telemetry');
            }
            return response.json();
        })
        .then(data => {
            initGenerationTrendChart(data.generation_trend, data.forecast_7d);
            initSludgeTypeChart(data.sludge_types);
            initEquipmentDrynessChart(data.equipment_dryness);
        })
        .catch(err => {
            console.error('Failed to load dashboard charts:', err);
        });
});

function initGenerationTrendChart(trendData, forecastDays) {
    const ctx = document.getElementById('generationTrendChart');
    if (!ctx || !trendData) return;

    const histLabels = trendData.labels || [];
    const fDays = (forecastDays || []).slice(0, 4);
    const allLabels = histLabels.concat(fDays.map(d => `${d.date} (Est)`));

    const wwSeries = (trendData.wastewater_m3 || []).concat(fDays.map(() => null));
    const sludgeHist = (trendData.sludge_kg || []).concat(fDays.map(() => null));

    const forecastPad = histLabels.length > 0
        ? histLabels.slice(0, -1).map(() => null).concat([trendData.sludge_kg[trendData.sludge_kg.length - 1]])
        : [];
    const sludgeForecast = forecastPad.concat(fDays.map(d => d.predicted_wet_kg));

    new Chart(ctx, {
        type: 'bar',
        data: {
            labels: allLabels,
            datasets: [
                {
                    label: 'Wastewater Treated (m³)',
                    data: wwSeries,
                    backgroundColor: 'rgba(14, 165, 233, 0.68)',
                    borderColor: '#0284c7',
                    borderWidth: 1,
                    yAxisID: 'y_ww',
                    borderRadius: 4
                },
                {
                    label: 'Wet Sludge (kg)',
                    data: sludgeHist,
                    type: 'line',
                    borderColor: '#f59e0b',
                    backgroundColor: '#f59e0b',
                    tension: 0.25,
                    borderWidth: 2.5,
                    pointRadius: 4,
                    yAxisID: 'y_sludge'
                },
                {
                    label: 'AI 4-Day Sludge Forecast (kg)',
                    data: sludgeForecast,
                    type: 'line',
                    borderColor: '#0f766e',
                    backgroundColor: 'rgba(16, 185, 129, 0.12)',
                    borderDash: [5, 4],
                    tension: 0.25,
                    borderWidth: 2.5,
                    pointRadius: 4,
                    pointStyle: 'rectRot',
                    yAxisID: 'y_sludge'
                }
            ]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            interaction: { mode: 'index', intersect: false },
            plugins: {
                legend: {
                    position: 'top',
                    labels: { boxWidth: 12, padding: 12, color: '#334155', font: { size: 11 } }
                },
                tooltip: {
                    callbacks: {
                        label: function(context) {
                            if (context.raw === null || context.raw === undefined) return null;
                            const label = context.dataset.label || '';
                            if (label.includes('Wastewater')) return ` ${label}: ${context.raw.toLocaleString()} m³`;
                            return ` ${label}: ${context.raw.toLocaleString()} kg`;
                        }
                    }
                }
            },
            scales: {
                x: {
                    grid: { display: false },
                    ticks: { color: '#475569', font: { size: 10 } }
                },
                y_ww: {
                    type: 'linear',
                    display: true,
                    position: 'left',
                    title: { display: true, text: 'Wastewater (m³)', color: '#475569', font: { size: 10 } },
                    grid: { color: '#f1f5f9' },
                    ticks: { color: '#475569', font: { size: 9 } }
                },
                y_sludge: {
                    type: 'linear',
                    display: true,
                    position: 'right',
                    title: { display: true, text: 'Wet Sludge (kg)', color: '#475569', font: { size: 10 } },
                    grid: { drawOnChartArea: false },
                    ticks: { color: '#475569', font: { size: 9 } }
                }
            }
        }
    });
}

function initSludgeTypeChart(chartData) {
    const ctx = document.getElementById('sludgeTypeChart');
    if (!ctx || !chartData) return;

    new Chart(ctx, {
        type: 'doughnut',
        data: {
            labels: chartData.labels,
            datasets: [{
                data: chartData.data,
                backgroundColor: ['#0ea5e9', '#10b981', '#f59e0b', '#6366f1', '#ec4899'],
                borderWidth: 2,
                borderColor: '#ffffff'
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: {
                    position: 'bottom',
                    labels: { boxWidth: 10, padding: 10, color: '#334155', font: { size: 10 } }
                },
                tooltip: {
                    callbacks: {
                        label: function(context) {
                            return ` ${context.label}: ${context.raw} m³`;
                        }
                    }
                }
            },
            cutout: '64%'
        }
    });
}

function initEquipmentDrynessChart(equipData) {
    const ctx = document.getElementById('equipmentDrynessChart');
    if (!ctx || !equipData || !equipData.labels || equipData.labels.length === 0) return;

    new Chart(ctx, {
        type: 'bar',
        data: {
            labels: equipData.labels,
            datasets: [{
                label: 'Achieved Cake Solids (% DS)',
                data: equipData.data,
                backgroundColor: 'rgba(16, 185, 129, 0.78)',
                borderColor: '#059669',
                borderWidth: 1,
                borderRadius: 4
            }]
        },
        options: {
            indexAxis: 'y',
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: { display: false },
                tooltip: {
                    callbacks: {
                        label: ctxItem => ` Achieved Dryness: ${ctxItem.raw}% DS`
                    }
                }
            },
            scales: {
                x: {
                    min: 0,
                    max: 50,
                    grid: { color: '#f1f5f9' },
                    ticks: { color: '#475569', stepSize: 10, maxTicksLimit: 6, callback: v => v + '%', font: { size: 10 } }
                },
                y: {
                    grid: { display: false },
                    ticks: { color: '#334155', font: { size: 10 } }
                }
            }
        }
    });
}
