# Wift – Seguimiento de vehículos en taller (Odoo 19)

Agrega al portal de clientes la sección **Mis autos en taller** (`/my/taller`), donde cada cliente ve:

- **Dónde está su auto**: nombre del taller, dirección, teléfono, horario, botón "Cómo llegar" y mapa.
- **Estado de la reparación**: línea de pasos (Recibido → Diagnóstico → En reparación → Control de calidad → Listo para retiro → Entregado), avisos cuando está esperando aprobación o repuestos, fecha de ingreso y entrega estimada.
- **Actualizaciones**: historial con fecha, texto y fotos. Los cambios de estado se registran solos.
- **Mensajes** con el equipo (chatter del portal). El cliente recibe un correo con cada actualización.

## Uso interno (backend)

Flota → Taller → **Talleres**: registrar los talleres con su dirección.
Flota → Taller → **Ingresos a taller**: crear el ingreso (vehículo, cliente, taller), mover el estado con los botones y agregar actualizaciones en la pestaña "Actualizaciones" (con fotos y el interruptor "Visible para el cliente" para notas internas). El botón "Vista del cliente" abre lo que ve el cliente.
En la ficha del vehículo aparece el botón **Taller** con su historial.

## Quién ve qué

Un usuario del portal ve los ingresos cuyo **Cliente** sea su empresa (o un contacto de ella). El cliente se completa solo con la empresa del conductor del vehículo y se puede cambiar. Las actualizaciones marcadas como no visibles nunca llegan al portal.

## Instalación

1. Copiar la carpeta `wift_taller_seguimiento` al repositorio de módulos del Odoo (en Odoo.sh: al repo del proyecto, en una rama de staging primero).
2. Actualizar la lista de aplicaciones e instalar **Wift - Seguimiento de vehículos en taller**.
3. Dependencias: `fleet`, `portal`, `mail` (todas estándar).

## Menú del portal

Las páginas de taller muestran el menú de secciones de Wift: Inicio, Evaluación, Flota, **En taller**, Facturas, Gastos, Casos, Siniestros y Dashboard GPS. El Dashboard GPS sólo aparece si la empresa del cliente tiene marcado **Dashboard en portal** (ficha del contacto, pestaña Ventas y compras). Las rutas de cada sección están en `WIFT_PORTAL_SECTIONS` (`controllers/portal.py`); revísalas contra las URLs reales de `/fleet-portal`.

## Integración con /fleet-portal

El portal actual de Wift usa un módulo propio en `/fleet-portal`. Este módulo usa el portal estándar de Odoo (`/my/taller`) para no depender de ese código. Para mostrarlo dentro de `/fleet-portal` basta un enlace o reutilizar las plantillas `wift_taller_seguimiento.portal_my_workshop_visits` y `wift_taller_seguimiento.portal_my_workshop_visit` desde ese módulo.

## Pruebas

Probado en Odoo 19.0 Community (instalación limpia + 4 pruebas automáticas: flujo de estados, reglas de acceso entre clientes, renderizado del portal y menú de secciones):

    odoo-bin -d <db> -i wift_taller_seguimiento --test-tags /wift_taller_seguimiento --stop-after-init
