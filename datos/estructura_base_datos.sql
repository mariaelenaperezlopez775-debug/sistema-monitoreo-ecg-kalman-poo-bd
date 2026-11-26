-- ==============================================================================
-- UNIVERSIDAD POLITÉCNICA DE CHIAPAS - INGENIERÍA BIOMÉDICA
-- ACTIVIDAD INTEGRADORA UNIDAD III: POO Y BASES DE DATOS
-- Docente: Dr. Christian Roberto Ibáñez Nangüelú
-- ARCHIVO: estructura_base_datos.sql
-- DESCRIPCIÓN:
--   Estructura relacional normalizada para phpMyAdmin / MySQL / MariaDB.
--   Incluye llaves primarias, llaves foráneas con integridad referencial,
--   tabla de usuarios con roles para autenticación, sesiones y mediciones.
-- ==============================================================================

-- 1. CREACIÓN DE LA BASE DE DATOS
CREATE DATABASE IF NOT EXISTS `sistema_biomedico` 
CHARACTER SET utf8mb4 
COLLATE utf8mb4_unicode_ci;

USE `sistema_biomedico`;

-- Desactivar temporalmente revisión de llaves foráneas para recreación limpia
SET FOREIGN_KEY_CHECKS = 0;
DROP TABLE IF EXISTS `mediciones`;
DROP TABLE IF EXISTS `sesiones`;
DROP TABLE IF EXISTS `usuarios`;
SET FOREIGN_KEY_CHECKS = 1;

-- 2. TABLA: usuarios (Para Criterio 2: Autenticación de Usuarios)
CREATE TABLE `usuarios` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `username` VARCHAR(50) NOT NULL UNIQUE COMMENT 'Nombre de usuario único para login',
    `password_hash` VARCHAR(128) NOT NULL COMMENT 'Contraseña en texto plano o hash seguro',
    `nombre_completo` VARCHAR(100) NOT NULL COMMENT 'Nombre completo del operador o estudiante',
    `rol` ENUM('Administrador', 'Operador', 'Estudiante', 'Médico') DEFAULT 'Operador',
    `fecha_registro` DATETIME DEFAULT CURRENT_TIMESTAMP,
    INDEX `idx_usuario_login` (`username`, `password_hash`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 3. TABLA: sesiones (Para Criterios 1, 3 y 4: Registro y Modificación)
CREATE TABLE `sesiones` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `usuario_id` INT NOT NULL COMMENT 'Llave foránea al usuario autenticado',
    `tipo_sensor` VARCHAR(50) NOT NULL DEFAULT 'ECG / Biomédico' COMMENT 'Tipo de sensor utilizado',
    `sujeto_estudio` VARCHAR(100) NOT NULL DEFAULT 'Sujeto de Prueba' COMMENT 'Nombre o código del sujeto evaluado',
    `fecha_hora` DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT 'Marca temporal de inicio de sesión',
    `frecuencia_card_bpm` DECIMAL(5,2) DEFAULT NULL COMMENT 'Frecuencia cardíaca media (BPM)',
    `observaciones` TEXT DEFAULT NULL COMMENT 'Notas clínicas o diagnósticas modificables',
    CONSTRAINT `fk_sesion_usuario` FOREIGN KEY (`usuario_id`) 
        REFERENCES `usuarios` (`id`) 
        ON DELETE CASCADE 
        ON UPDATE CASCADE,
    INDEX `idx_sesion_fecha` (`fecha_hora`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 4. TABLA: mediciones (Para Criterio 3: Almacenamiento continuo íntegro)
CREATE TABLE `mediciones` (
    `id` BIGINT AUTO_INCREMENT PRIMARY KEY,
    `sesion_id` INT NOT NULL COMMENT 'Llave foránea vinculada a la sesión activa',
    `timestamp` DATETIME(3) NOT NULL COMMENT 'Fecha y hora con precisión de milisegundos',
    `valor_original` DECIMAL(7,3) NOT NULL COMMENT 'Lectura directa cruda del sensor',
    `valor_kalman` DECIMAL(7,3) NOT NULL COMMENT 'Estimación filtrada estocástica por Kalman',
    CONSTRAINT `fk_medicion_sesion` FOREIGN KEY (`sesion_id`) 
        REFERENCES `sesiones` (`id`) 
        ON DELETE CASCADE 
        ON UPDATE CASCADE,
    INDEX `idx_medicion_tiempo` (`timestamp`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ==============================================================================
-- DATOS INICIALES SEMILLA (SEED DATA)
-- ==============================================================================

-- Usuarios de prueba preconfigurados para la demostración ante el docente
INSERT INTO `usuarios` (`username`, `password_hash`, `nombre_completo`, `rol`) VALUES
('admin', 'admin123', 'Administrador del Sistema', 'Administrador'),
('docente', 'ibanez2026', 'Dr. Christian Roberto Ibáñez Nangüelú', 'Médico'),
('equipo', 'biomedica', 'Equipo de Ingeniería Biomédica', 'Estudiante');

-- Sesión de ejemplo inicial
INSERT INTO `sesiones` (`usuario_id`, `tipo_sensor`, `sujeto_estudio`, `frecuencia_card_bpm`, `observaciones`) VALUES
(1, 'ECG AD8232', 'Paciente de Control 01', 75.00, 'Trazado basal en reposo sin arritmias detectadas.');

-- Muestras iniciales de calibración
INSERT INTO `mediciones` (`sesion_id`, `timestamp`, `valor_original`, `valor_kalman`) VALUES
(1, '2026-11-25 08:00:00.000', 0.120, 0.115),
(1, '2026-11-25 08:00:00.020', 1.450, 1.380),
(1, '2026-11-25 08:00:00.040', -0.350, -0.320);
