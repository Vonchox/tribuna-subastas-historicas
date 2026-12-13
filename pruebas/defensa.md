# Pruebas de Tribuna

## Recorrido manual

1. Abre la [sala](http://127.0.0.1:8094/). Como visitante puedes ver el precio y el historial. Pulsa **Ingresar para pujar** y comprueba que se abre `/login`. Selecciona **Postor 1**, cambia la contraseña por una incorrecta y verifica el aviso. Vuelve a seleccionar la cuenta y pulsa **Entrar a Tribuna**. La sala vuelve al mismo lote y muestra el saldo del postor.
2. En una segunda pestaña independiente, abre [la página de acceso](http://127.0.0.1:8094/login) y entra como **Postor 2**. Ambos ven la misma oferta mínima. Confirma una oferta en la primera pestaña y comprueba el precio y el historial al volver a la segunda. Recarga y verifica que cada pestaña sigue usando su cuenta.
3. En otra pestaña inicia sesión como **Moderación**. La interfaz abre **Gestión**. Pulsa **Consultar la API** e importa el reloj solar de bolsillo. Comprueba la historia y el enlace al museo. Usa **Crear lote con foto** y selecciona un JPG, PNG o WebP. Los dos lotes quedan en borrador.
4. Vuelve al lote activo y usa **Cerrar y adjudicar**. El historial se conserva y al ganador se le descuenta el importe de su cuenta. Después puedes abrir el lote que registraste con tu foto.

## Demostración reproducible con Postman

Desde la carpeta del proyecto levanta una instancia de prueba con una base temporal. La sala principal queda disponible para el recorrido manual.

```powershell
docker compose run -d --no-deps --rm --name tribuna-demo --publish 127.0.0.1:8095:8000 --env SUBASTA_DB=/tmp/demo.db api
```

Cuando `http://127.0.0.1:8095/health` devuelva `ok`, importa la [colección](Tribuna.postman_collection.json) en Postman Desktop y ejecútala en orden. Para **Crear lote manual con foto**, selecciona el archivo `frontend/imagenes/cleveland/122167.jpg` en el campo `foto` si Postman te pide volver a vincularlo.

También puedes ejecutar la misma colección con Newman desde la raíz, donde el archivo de prueba se carga por su ruta relativa:

```powershell
npx --yes newman@6.2.2 run pruebas/Tribuna.postman_collection.json --bail failure
```

| Escenario | Resultado esperado |
| --- | --- |
| Pantalla de acceso en modo demostración | Puede solicitar los nombres de las tres cuentas de prueba. |
| Login inválido o puja de visitante | `401`. |
| Un postor intenta gestionar o moderación intenta pujar | `403`. |
| Importación de Cleveland y subida de JPG | Dos lotes en borrador. El importado incluye historia y enlace al museo. La foto subida se puede recuperar como JPEG. |
| Postor ofrece más de sus 500 créditos | `409` con `SALDO_INSUFICIENTE`. |
| Fallo simulado antes de actualizar liderazgo | `500` con `FALLO_SIMULADO`. El precio queda en 100 y el historial vacío. |
| Dos postores envían 110 al mismo tiempo | Un `201`, un `409`, una sola puja en el historial y 120 como nuevo mínimo. |
| Cierre repetido | Se rechaza el segundo cierre. El ganador conserva 390 créditos y el otro 500. |

La consola imprime la traza de la oferta aceptada. Búscala en **Explore → Tempo** de [Grafana](http://127.0.0.1:3194/) y en los registros de `docker logs tribuna-demo`. Para ver métricas históricas en **Explore → Prometheus**, realiza una operación en la sala principal y consulta `subasta_pujas_total`. Prometheus consulta ese servicio cada cinco segundos.

Después de Postman, ejecuta `docker restart tribuna-demo` y abre `http://127.0.0.1:8095/api/lotes/1`. Debe seguir cerrado con una sola oferta de 110 créditos. El lote con foto debe seguir abierto. Al terminar, ejecuta `docker stop tribuna-demo` para retirar la instancia de pruebas.
