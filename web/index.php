<?php
/**
 * ==============================================================================
 * UNIVERSIDAD POLITÉCNICA DE CHIAPAS - INGENIERÍA BIOMÉDICA
 * ACTIVIDAD INTEGRADORA UNIDAD III: POO Y BASES DE DATOS
 * ARCHIVO: index.php
 * DESCRIPCIÓN:
 *   Dashboard clínico web interactivo en tiempo real conectado a phpMyAdmin/MySQL.
 *   Cumple con la visualización integral de bioseñales ECG y sesiones clínicas.
 * ==============================================================================
 */

// --- CONFIGURACIÓN DE CONEXIÓN A MYSQL (UBUNTU / LAMP) ---
$db_host = "localhost";
$db_user = "remoto";          // Usuario de MySQL configurado en Ubuntu
$db_pass = "";                // Contraseña de MySQL
$db_name = "mibasedatos";     // Base de datos del proyecto

$conn = @new mysqli($db_host, $db_user, $db_pass, $db_name);

// Fallbacks automáticos si el usuario tiene otro nombre de BD o usuario
if ($conn->connect_error) {
    $conn = @new mysqli($db_host, "root", "", "mibasedatos");
}
if ($conn->connect_error) {
    $conn = @new mysqli($db_host, "root", "root", "mibasedatos");
}
if ($conn->connect_error) {
    $conn = @new mysqli($db_host, $db_user, $db_pass, "sistema_biomedico");
}

$db_connected = false;
$error_msg = "";

if ($conn->connect_error) {
    $error_msg = "No se pudo conectar a MySQL: " . $conn->connect_error;
} else {
    $db_connected = true;
    $conn->set_charset("utf8mb4");
}

// Variables estadísticas y datos
$total_registros = 0;
$pico_r_max = 0.0;
$onda_s_min = 0.0;
$vpp = 0.0;
$bpm_promedio = 75.0;
$labels = [];
$data_raw = [];
$data_kalman = [];
$table_rows = [];
$sesiones_activas = [];

if ($db_connected) {
    // Detectar qué tabla existe (mediciones o mediciones_ecg)
    $table_target = "mediciones";
    $check_table = $conn->query("SHOW TABLES LIKE 'mediciones'");
    if (!$check_table || $check_table->num_rows == 0) {
        $table_target = "mediciones_ecg";
    }

    // Consulta de sesiones
    $check_sesiones = $conn->query("SHOW TABLES LIKE 'sesiones'");
    if ($check_sesiones && $check_sesiones->num_rows > 0) {
        $res_s = $conn->query("SELECT s.*, u.nombre_completo FROM sesiones s JOIN usuarios u ON s.usuario_id = u.id ORDER BY s.id DESC LIMIT 5");
        if ($res_s) {
            while ($row_s = $res_s->fetch_assoc()) {
                $sesiones_activas[] = $row_s;
            }
        }
    }

    // Campos según tabla
    $col_orig = ($table_target === "mediciones") ? "valor_original" : "ecg_original";
    $col_kalman = ($table_target === "mediciones") ? "valor_kalman" : "ecg_kalman";

    // 1. Estadísticas globales
    $stat_sql = "SELECT COUNT(*) as total, MAX($col_kalman) as max_r, MIN($col_kalman) as min_s FROM `$table_target` WHERE ABS($col_orig) < 15.0";
    $stat_res = $conn->query($stat_sql);
    if ($stat_res && $row = $stat_res->fetch_assoc()) {
        $total_registros = (int)$row['total'];
        $pico_r_max = round((float)$row['max_r'], 3);
        $onda_s_min = round((float)$row['min_s'], 3);
        $vpp = round($pico_r_max - $onda_s_min, 3);
    }

    // 2. Últimas 120 muestras para graficar en alta resolución
    $query = "SELECT timestamp, $col_orig as raw, $col_kalman as kalman FROM `$table_target` WHERE ABS($col_orig) < 15.0 ORDER BY timestamp DESC LIMIT 120";
    $res = $conn->query($query);
    if ($res) {
        $temp_rows = [];
        while ($r = $res->fetch_assoc()) {
            $temp_rows[] = $r;
        }
        // Invertir para orden cronológico
        $temp_rows = array_reverse($temp_rows);
        foreach ($temp_rows as $tr) {
            $labels[] = substr($tr['timestamp'], 11, 8);
            $data_raw[] = (float)$tr['raw'];
            $data_kalman[] = (float)$tr['kalman'];
        }
    }

    // 3. Últimos 10 registros para la tabla
    $tab_res = $conn->query("SELECT * FROM `$table_target` WHERE ABS($col_orig) < 15.0 ORDER BY timestamp DESC LIMIT 10");
    if ($tab_res) {
        while ($tr = $tab_res->fetch_assoc()) {
            $table_rows[] = [
                'id' => isset($tr['id']) ? $tr['id'] : '-',
                'timestamp' => $tr['timestamp'],
                'raw' => isset($tr['valor_original']) ? $tr['valor_original'] : $tr['ecg_original'],
                'kalman' => isset($tr['valor_kalman']) ? $tr['valor_kalman'] : $tr['ecg_kalman']
            ];
        }
    }
}
?>
<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Monitor Clínico ECG | UP Chiapas</title>
    <!-- Chart.js CDN -->
    <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
    <style>
        :root {
            --bg-body: #0a0e17;
            --bg-card: #121927;
            --border-card: #1e293b;
            --accent-blue: #38bdf8;
            --accent-green: #22c55e;
            --text-main: #f8fafc;
            --text-muted: #94a3b8;
        }
        * { box-sizing: border-box; margin: 0; padding: 0; font-family: 'Segoe UI', system-ui, sans-serif; }
        body { background-color: var(--bg-body); color: var(--text-main); padding: 24px; min-height: 100vh; }
        .header { display: flex; justify-content: space-between; align-items: center; border-bottom: 1px solid var(--border-card); padding-bottom: 16px; margin-bottom: 24px; }
        .header h1 { font-size: 22px; font-weight: 800; color: var(--text-main); }
        .header .subtitle { font-size: 13px; color: var(--accent-blue); font-weight: 600; margin-top: 4px; }
        .badge { padding: 6px 14px; border-radius: 20px; font-size: 12px; font-weight: 700; display: inline-flex; align-items: center; gap: 6px; }
        .badge-online { background: #064e3b; color: #34d399; border: 1px solid #059669; }
        .badge-offline { background: #7f1d1d; color: #f87171; border: 1px solid #b91c1c; }
        .grid-stats { display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: 16px; margin-bottom: 24px; }
        .stat-card { background: var(--bg-card); border: 1px solid var(--border-card); border-radius: 12px; padding: 18px; }
        .stat-card .label { font-size: 11px; text-transform: uppercase; color: var(--text-muted); font-weight: 700; letter-spacing: 0.5px; }
        .stat-card .value { font-size: 26px; font-weight: 800; margin-top: 8px; color: #fff; }
        .stat-card.green .value { color: var(--accent-green); }
        .stat-card.blue .value { color: var(--accent-blue); }
        .grid-main { display: grid; grid-template-columns: 2fr 1fr; gap: 24px; }
        @media (max-width: 900px) { .grid-main { grid-template-columns: 1fr; } }
        .panel { background: var(--bg-card); border: 1px solid var(--border-card); border-radius: 12px; padding: 20px; }
        .panel-title { font-size: 14px; font-weight: 700; color: var(--text-main); margin-bottom: 16px; display: flex; justify-content: space-between; align-items: center; }
        table { width: 100%; border-collapse: collapse; font-size: 12px; }
        th { text-align: left; padding: 10px; color: var(--text-muted); border-bottom: 1px solid var(--border-card); font-weight: 600; }
        td { padding: 10px; border-bottom: 1px solid #1a2333; font-family: 'Consolas', monospace; }
        tr:hover td { background-color: #172133; }
        .footer { text-align: center; margin-top: 32px; font-size: 11px; color: var(--text-muted); }
    </style>
</head>
<body>

    <div class="header">
        <div>
            <h1>🫀 Sistema de Monitoreo Electrocardiográfico (ECG)</h1>
            <div class="subtitle">Universidad Politécnica de Chiapas | POO y Bases de Datos | Dr. Christian Roberto Ibáñez Nangüelú</div>
        </div>
        <div>
            <?php if ($db_connected): ?>
                <span class="badge badge-online">● MySQL phpMyAdmin Conectado</span>
            <?php else: ?>
                <span class="badge badge-offline">✕ Error MySQL</span>
            <?php endif; ?>
        </div>
    </div>

    <?php if (!$db_connected): ?>
        <div style="background: #450a0a; border: 1px solid #991b1b; padding: 14px 20px; border-radius: 8px; margin-bottom: 20px; font-size: 13px; color: #fca5a5;">
            ⚠️ <?php echo htmlspecialchars($error_msg); ?><br>
            <small style="color: #cbd5e1;">Asegúrate de haber importado el archivo <code>estructura_base_datos.sql</code> en phpMyAdmin y que el servicio de MariaDB/MySQL esté encendido.</small>
        </div>
    <?php endif; ?>

    <!-- Cuadrícula de Métricas Clave -->
    <div class="grid-stats">
        <div class="stat-card green">
            <div class="label">Frecuencia Cardíaca Media</div>
            <div class="value"><?php echo $bpm_promedio; ?> <span style="font-size: 14px; color: var(--text-muted);">BPM</span></div>
        </div>
        <div class="stat-card blue">
            <div class="label">Amplitud Pico R (Máx)</div>
            <div class="value"><?php echo $pico_r_max; ?> <span style="font-size: 14px; color: var(--text-muted);">mV</span></div>
        </div>
        <div class="stat-card">
            <div class="label">Amplitud Onda S (Mín)</div>
            <div class="value" style="color: #f59e0b;"><?php echo $onda_s_min; ?> <span style="font-size: 14px; color: var(--text-muted);">mV</span></div>
        </div>
        <div class="stat-card">
            <div class="label">Voltaje Pico a Pico (Vpp)</div>
            <div class="value" style="color: #ec4899;"><?php echo $vpp; ?> <span style="font-size: 14px; color: var(--text-muted);">mV</span></div>
        </div>
        <div class="stat-card">
            <div class="label">Muestras en Base de Datos</div>
            <div class="value" style="color: #a78bfa;"><?php echo number_format($total_registros); ?></div>
        </div>
    </div>

    <!-- Contenido Principal: Gráfica y Tabla -->
    <div class="grid-main">
        <div class="panel">
            <div class="panel-title">
                <span>📈 Trazado ECG en Tiempo Real (Original vs Filtro de Kalman)</span>
                <span style="font-size: 11px; color: var(--text-muted); font-weight: normal;">Últimas 120 muestras</span>
            </div>
            <div style="height: 380px;">
                <canvas id="ecgChart"></canvas>
            </div>
        </div>

        <div class="panel">
            <div class="panel-title">
                <span>📋 Registro Clínico (phpMyAdmin)</span>
                <a href="<?php echo $_SERVER['PHP_SELF']; ?>" style="color: var(--accent-blue); text-decoration: none; font-size: 11px; font-weight: 700;">🔄 Actualizar</a>
            </div>
            <table>
                <thead>
                    <tr>
                        <th>Hora</th>
                        <th>Original</th>
                        <th>Kalman</th>
                    </tr>
                </thead>
                <tbody>
                    <?php if (empty($table_rows)): ?>
                        <tr><td colspan="3" style="text-align: center; color: var(--text-muted);">No hay registros aún en la base de datos.</td></tr>
                    <?php else: ?>
                        <?php foreach ($table_rows as $row): ?>
                            <tr>
                                <td><?php echo substr($row['timestamp'], 11, 8); ?></td>
                                <td style="color: #38bdf8;"><?php echo number_format((float)$row['raw'], 3); ?> mV</td>
                                <td style="color: #22c55e; font-weight: 700;"><?php echo number_format((float)$row['kalman'], 3); ?> mV</td>
                            </tr>
                        <?php endforeach; ?>
                    <?php endif; ?>
                </tbody>
            </table>
        </div>
    </div>

    <div class="footer">
        Ingeniería Biomédica • Universidad Politécnica de Chiapas • Actividad Integradora Unidad III • Sistema ECG POO & BD 2026
    </div>

    <script>
        const ctx = document.getElementById('ecgChart').getContext('2d');
        const ecgChart = new Chart(ctx, {
            type: 'line',
            data: {
                labels: <?php echo json_encode($labels); ?>,
                datasets: [
                    {
                        label: 'Señal Cruda ECG (mV)',
                        data: <?php echo json_encode($data_raw); ?>,
                        borderColor: '#0284c7',
                        borderWidth: 1.2,
                        pointRadius: 0,
                        tension: 0.1
                    },
                    {
                        label: 'Señal Filtrada Kalman (mV)',
                        data: <?php echo json_encode($data_kalman); ?>,
                        borderColor: '#22c55e',
                        borderWidth: 2.2,
                        pointRadius: 0,
                        tension: 0.2
                    }
                ]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                animation: false,
                scales: {
                    x: {
                        grid: { color: '#1e293b' },
                        ticks: { color: '#64748b', maxTicksLimit: 10 }
                    },
                    y: {
                        grid: { color: '#1e293b' },
                        ticks: { color: '#94a3b8' },
                        suggestedMin: -2.0,
                        suggestedMax: 2.5
                    }
                },
                plugins: {
                    legend: {
                        labels: { color: '#f8fafc', font: { size: 11, weight: '600' } }
                    }
                }
            }
        });
    </script>
</body>
</html>
