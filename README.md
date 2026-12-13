# Farho Local (UDP) para Home Assistant

Integración personalizada experimental para radiadores Farho/Nexho accesibles por UDP en la red local. No necesita nube ni dependencias externas.

## Instalación con HACS

Este proyecto no está incluido en el catálogo oficial de HACS. Para instalarlo como repositorio personalizado:

1. En HACS, abre el menú de **Repositorios personalizados**.
2. Añade `https://github.com/diegoscorpions/farho_nexho` con el tipo **Integración**.
3. Busca **Farho Local (UDP)** y descárgala.
4. Reinicia Home Assistant y configura la integración siguiendo los pasos 3 y 4 de la instalación manual.

## Instalación manual

1. Copia `custom_components/farho_local` en `/config/custom_components/farho_local` de Home Assistant.
2. Reinicia Home Assistant.
3. En **Ajustes → Dispositivos y servicios → Añadir integración**, busca **Farho Local (UDP)**.
4. Introduce el nombre, la IP local de la centralita, el puerto UDP (normalmente `6653`) y el identificador de canal (por ejemplo `1#1#0#0`). Configura cada radiador como una entrada independiente.

La integración comprueba la respuesta antes de guardar. Asigna una IP fija o una reserva DHCP a la centralita para evitar que cambie. La comunicación no está cifrada ni autenticada: limita el acceso a tu red local.

## Funciones y limitaciones

* Lectura cada 30 segundos de la temperatura ambiente y de consigna.
* Cada lectura admite hasta tres intentos, con 4 segundos de espera por intento y 0,5 segundos entre intentos, si no llega respuesta UDP. Si todos fallan, la entidad pasa a **No disponible**; no se presentan lecturas antiguas como actuales. Las órdenes de consigna no se reintentan.
* Cambio de consigna en pasos de 0,5 °C. El intervalo de 5 a 35 °C es una **suposición**, no un límite confirmado del equipo.
* El atributo `raw_status` muestra el byte de estado sin interpretar y `raw_response` muestra la respuesta recibida.
* El modo mostrado en Home Assistant es siempre **Calor** para poder exponer la entidad climática. **No indica si el radiador está encendido o calentando**. No se envían comandos para encender, apagar o cambiar de modo, pues aún no se conocen.
* La numeración de canales adicionales es una hipótesis; comprueba el identificador de cada radiador con tu instalación.

Si no hay respuesta, comprueba conectividad UDP, IP, puerto e identificador. Los errores de comunicación y respuestas inesperadas aparecen en los registros de Home Assistant.

Para actualizar una instalación existente, sustituye los archivos de la integración instalada y reinicia Home Assistant. Conserva el nombre de carpeta y dominio de tu instalación; no instales una segunda copia en paralelo. Los reintentos toleran pérdidas puntuales, pero no solucionan un problema persistente de red o del equipo.

### Instalaciones iniciales en una carpeta `farho`

El nombre de carpeta de esta publicación es `farho_local`. Si tu instalación inicial usa `custom_components/farho`, no añadas además la copia de HACS: podrían duplicarse los sondeos y las entidades.

Para seguir con esa instalación, actualiza manualmente los archivos dentro de `farho`. Para pasar a la estructura publicada, haz una copia de seguridad de Home Assistant, elimina la entrada antigua desde **Dispositivos y servicios**, retira la carpeta antigua y luego instala y configura `farho_local`. Comprueba los identificadores de las nuevas entidades y actualiza las automatizaciones que los utilicen.

## Protocolo conocido

La consulta `D#1#1#0#0*?T/` devuelve, por ejemplo, `ok,23,9,149` terminado en byte nulo. Los campos son temperatura ambiente, estado sin interpretar y consigna. En las temperaturas, el bit 128 añade medio grado: `149` representa 21,5 °C. La orden `D#1#1#0#0*T149/` establece esa consigna y responde `OK`.

No se ha comprobado el funcionamiento con todos los modelos ni los límites reales de temperatura. Prueba primero con tu propio dispositivo y supervisa su comportamiento.

## Pruebas y colaboración

Las pruebas usan un simulador UDP local y no envían órdenes al hardware:

```bash
PYTHONDONTWRITEBYTECODE=1 python -m unittest discover -s tests -v
```

Se han comprobado lecturas y cambios de consigna en una instalación real; esto no certifica otros equipos ni versiones de Home Assistant.

Comunica errores en [Issues](https://github.com/diegoscorpions/farho_nexho/issues), indicando la versión de Home Assistant, el modelo y el mensaje de error. No publiques credenciales, copias completas de configuración ni datos personales.

Proyecto independiente, sin afiliación oficial con Farho, Nexho ni Home Assistant.

## Licencia

[MIT](LICENSE).
