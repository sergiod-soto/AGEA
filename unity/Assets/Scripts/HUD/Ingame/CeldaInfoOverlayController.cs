// Assets/Scripts/HUD/Ingame/CeldaInfoOverlayController.cs
using System;
using System.Collections.Generic;
using System.Text;
using Assets.Scripts.Core.Logica.Foco;
using Assets.Scripts.Core.Mundo.Datos;
using Newtonsoft.Json.Linq;
using TMPro;
using UnityEngine;
using UnityEngine.UI;
#if ENABLE_INPUT_SYSTEM
using UnityEngine.InputSystem;
#endif

namespace Assets.Scripts.HUD.Ingame
{
    /// <summary>
    /// Overlay lateral derecho que muestra la información completa de una celda
    /// seleccionada por clic (condiciones atmosféricas, suelo y lista de elementos).
    /// Al hacer clic en un elemento de la lista, el panel pasa a mostrar exclusivamente
    /// los stats del elemento seleccionado y la cámara lo sigue si se mueve.
    /// </summary>
    public class CeldaInfoOverlayController : MonoBehaviour
    {
        public static CeldaInfoOverlayController Instance { get; private set; }

        [Header("Referencias UI")]
        [SerializeField] private GameObject panelRaiz;
        [SerializeField] private TMP_Text textoTituloCoordenadas;
        [SerializeField] private TMP_Text textoSeccionAtmosfera;
        [SerializeField] private TMP_Text textoSeccionSuelo;
        [SerializeField] private TMP_Text textoSeccionElementos;
        [SerializeField] private Button botonCerrar;

        [Header("Vistas y Navegación")]
        [SerializeField] private GameObject bloqueVistaCelda;
        [SerializeField] private GameObject bloqueVistaElemento;
        [SerializeField] private Transform contenedorListaElementos;
        [SerializeField] private TMP_Text textoDetalleElementoGeneral;
        [SerializeField] private TMP_Text textoDetalleElementoStats;
        [SerializeField] private Button botonVolverACelda;
        [SerializeField] private TMP_Text textoBotonVolver;

        public bool IsAbierto => panelRaiz != null && panelRaiz.activeSelf;
        public bool EstaEnModoElemento => _idElementoSeleccionado > 0;

        private TraductorMundo _traductorMundo;
        private CamaraLogica _camaraLogica;
        private Vector2Int _celdaActual = Vector2Int.zero;
        private bool _tieneCeldaSeleccionada = false;
        private long _idElementoSeleccionado = -1;

        /// <summary>
        /// Quita prefijos como 'Suelo_' (ej. 'Suelo_Piedra' -> 'Piedra', 'Suelo_Oceano' -> 'Oceano').
        /// </summary>
        public static string FormatearNombreTipo(string nombre)
        {
            if (string.IsNullOrEmpty(nombre)) return "Desconocido";
            if (nombre.StartsWith("Suelo_", StringComparison.OrdinalIgnoreCase))
            {
                return nombre.Substring("Suelo_".Length);
            }
            return nombre;
        }

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
        private static void AutoInicializar()
        {
            if (UnityEngine.Object.FindAnyObjectByType<CeldaInfoOverlayController>() == null)
            {
                var go = new GameObject("CeldaInfoOverlayController", typeof(CeldaInfoOverlayController));
                UnityEngine.Object.DontDestroyOnLoad(go);
            }
        }

#if UNITY_EDITOR
        [UnityEditor.MenuItem("AGEA/Configurar Overlay de Celda en Escena")]
        public static void ConfigurarEnEscenaEditor()
        {
            var controller = UnityEngine.Object.FindAnyObjectByType<CeldaInfoOverlayController>();
            if (controller == null)
            {
                var go = new GameObject("CeldaInfoOverlayController", typeof(CeldaInfoOverlayController));
                controller = go.GetComponent<CeldaInfoOverlayController>();
            }
            controller.ConstruirUIDinamicaSiEsNecesario();
            UnityEditor.EditorUtility.SetDirty(controller.gameObject);
            Debug.Log("[CeldaInfoOverlayController] Overlay de celda configurado en la escena correctamente.");
        }
#endif

        private void Awake()
        {
            if (Instance != null && Instance != this)
            {
                Destroy(gameObject);
                return;
            }
            Instance = this;

            ConstruirUIDinamicaSiEsNecesario();
        }

        private void Start()
        {
            ConectarTraductor();
            ConectarCamara();
        }

        private void OnDestroy()
        {
            if (_traductorMundo != null)
            {
                _traductorMundo.OnDatosActualizados -= RefrescarDatos;
            }
        }

        private void Update()
        {
            if (_traductorMundo == null)
            {
                ConectarTraductor();
            }
            if (_camaraLogica == null)
            {
                ConectarCamara();
            }

            // Tecla Escape: si está en detalle de elemento vuelve a la celda; si está en celda, cierra el overlay
            if (IsAbierto)
            {
                bool escape = false;
#if ENABLE_INPUT_SYSTEM
                if (Keyboard.current != null && Keyboard.current.escapeKey.wasPressedThisFrame)
                {
                    escape = true;
                }
#endif
#if ENABLE_LEGACY_INPUT_MANAGER
                if (Input.GetKeyDown(KeyCode.Escape))
                {
                    escape = true;
                }
#endif
                if (escape)
                {
                    if (_idElementoSeleccionado > 0)
                    {
                        VolverACelda();
                    }
                    else
                    {
                        Ocultar();
                    }
                }
            }
        }

        private void ConectarTraductor()
        {
            if (_traductorMundo != null) return;
            _traductorMundo = UnityEngine.Object.FindAnyObjectByType<TraductorMundo>();
            if (_traductorMundo != null)
            {
                _traductorMundo.OnDatosActualizados += RefrescarDatos;
            }
        }

        private void ConectarCamara()
        {
            if (_camaraLogica != null) return;
            _camaraLogica = UnityEngine.Object.FindAnyObjectByType<CamaraLogica>();
            if (_camaraLogica == null && Camera.main != null)
            {
                _camaraLogica = Camera.main.GetComponent<CamaraLogica>();
            }
        }

        /// <summary>
        /// Muestra el panel con la información de la celda indicada.
        /// </summary>
        public void MostrarCelda(int x, int y)
        {
            _celdaActual = new Vector2Int(x, y);
            _tieneCeldaSeleccionada = true;
            _idElementoSeleccionado = -1;

            if (_camaraLogica != null)
            {
                _camaraLogica.DejarDeSeguirConCamara();
            }

            ConstruirUIDinamicaSiEsNecesario();

            if (panelRaiz != null)
            {
                panelRaiz.SetActive(true);
            }

            RefrescarDatos();
        }

        /// <summary>
        /// Selecciona un elemento específico para ver sus stats exclusivos y seguirlo con la cámara.
        /// </summary>
        public void SeleccionarElemento(long idElemento)
        {
            _idElementoSeleccionado = idElemento;

            ConectarCamara();
            if (_camaraLogica != null)
            {
                _camaraLogica.SeguirElemento(idElemento);
            }

            RefrescarDatos();
        }

        /// <summary>
        /// Vuelve de la vista de elemento a la vista general de la celda.
        /// </summary>
        public void VolverACelda()
        {
            _idElementoSeleccionado = -1;
            if (_camaraLogica != null)
            {
                _camaraLogica.DejarDeSeguirConCamara();
            }
            RefrescarDatos();
        }

        public void Ocultar()
        {
            _tieneCeldaSeleccionada = false;
            _idElementoSeleccionado = -1;
            if (_camaraLogica != null)
            {
                _camaraLogica.DejarDeSeguirConCamara();
            }
            if (panelRaiz != null)
            {
                panelRaiz.SetActive(false);
            }
        }

        public void RefrescarDatos()
        {
            if (!_tieneCeldaSeleccionada || !IsAbierto) return;
            if (_traductorMundo == null) ConectarTraductor();

            if (_idElementoSeleccionado > 0)
            {
                RefrescarDetalleElemento();
            }
            else
            {
                RefrescarVistaCelda();
            }
        }

        private void RefrescarVistaCelda()
        {
            if (bloqueVistaCelda != null) bloqueVistaCelda.SetActive(true);
            if (bloqueVistaElemento != null) bloqueVistaElemento.SetActive(false);

            int x = _celdaActual.x;
            int y = _celdaActual.y;

            // Encabezado de la celda
            if (textoTituloCoordenadas != null)
            {
                var atmHeader = _traductorMundo?.ObtenerAtmosfera(x, y);
                if (atmHeader != null)
                {
                    float sHeader = atmHeader.PorcentajeSol > 0f ? atmHeader.PorcentajeSol : Mathf.Clamp((atmHeader.Radiacion / 1000f) * 100f, 0f, 100f);
                    float lHeader = atmHeader.PorcentajeLluvia > 0f ? atmHeader.PorcentajeLluvia : (atmHeader.Lluvia > 0f ? Mathf.Clamp(50f + (atmHeader.Lluvia / 0.002f) * 50f, 50f, 100f) : (atmHeader.Nube > 0f ? Mathf.Clamp((atmHeader.Nube / 1.0e-4f) * 49f, 0f, 49f) : 0f));
                    textoTituloCoordenadas.text = $"CELDA <color=#55DDFF>({x}, {y})</color>\n<size=12><color=#FFEE55>Sol: {sHeader:F1}%</color>   <color=#55DDFF>Lluvia: {lHeader:F1}%</color></size>";
                }
                else
                {
                    textoTituloCoordenadas.text = $"CELDA <color=#55DDFF>({x}, {y})</color>";
                }
            }

            // 1. CONDICIONES ATMOSFÉRICAS (Primero)
            if (textoSeccionAtmosfera != null)
            {
                if (_traductorMundo != null)
                {
                    var atm = _traductorMundo.ObtenerAtmosfera(x, y);
                    textoSeccionAtmosfera.text = FormatearAtmosfera(atm);
                }
                else
                {
                    textoSeccionAtmosfera.text = "<i>(Sin datos de atmósfera)</i>";
                }
            }

            // 2. TERRENO / SUELO (Segundo)
            if (textoSeccionSuelo != null)
            {
                if (_traductorMundo != null && _traductorMundo.TryObtenerSuelo(x, y, out var suelo) && suelo?.Elemento != null)
                {
                    var sb = new StringBuilder();
                    string tipoSuelo = FormatearNombreTipo(suelo.Elemento.Clase);
                    sb.AppendLine($"<b>Tipo:</b> <color=#55DDFF>{tipoSuelo}</color>");
                    sb.AppendLine($"<b>ID:</b> #{suelo.Elemento.IdElemento}  |  <b>Capa:</b> {suelo.Elemento.Capa}");
                    sb.AppendLine("<b>Comportamientos:</b>");
                    sb.Append(FormatearComportamientos(suelo.Comportamientos));
                    textoSeccionSuelo.text = sb.ToString();
                }
                else
                {
                    textoSeccionSuelo.text = "<i>(Fuera del foco o sin suelo visible)</i>";
                }
            }

            // 3. ELEMENTOS (Tercero, como lista interactiva)
            List<ElementoConComportamientos> elementos = null;
            _traductorMundo?.TryObtenerElementos(x, y, out elementos);
            ActualizarListaElementos(elementos);
        }

        private void ActualizarListaElementos(List<ElementoConComportamientos> elementos)
        {
            if (contenedorListaElementos == null) return;

            // Limpiar botones de elementos anteriores
            for (int i = contenedorListaElementos.childCount - 1; i >= 0; i--)
            {
                Destroy(contenedorListaElementos.GetChild(i).gameObject);
            }

            if (elementos == null || elementos.Count == 0)
            {
                if (textoSeccionElementos != null)
                {
                    textoSeccionElementos.gameObject.SetActive(true);
                    textoSeccionElementos.text = "<i>(Ningún elemento en esta casilla)</i>";
                }
                contenedorListaElementos.gameObject.SetActive(false);
                return;
            }

            if (textoSeccionElementos != null)
            {
                textoSeccionElementos.gameObject.SetActive(false);
            }
            contenedorListaElementos.gameObject.SetActive(true);

            for (int i = 0; i < elementos.Count; i++)
            {
                var entrada = elementos[i];
                if (entrada?.Elemento == null) continue;

                long idElem = entrada.Elemento.IdElemento;
                string nombreClase = FormatearNombreTipo(entrada.Elemento.Clase);
                string tipoElem = FormatearNombreTipo(entrada.Elemento.TipoElemento);

                // Tarjeta / Botón interactivo para este elemento
                var itemGo = new GameObject($"ItemElemento_{idElem}", typeof(RectTransform), typeof(Image), typeof(Button), typeof(VerticalLayoutGroup));
                itemGo.transform.SetParent(contenedorListaElementos, false);

                var img = itemGo.GetComponent<Image>();
                img.color = new Color(0.18f, 0.20f, 0.27f, 1f);

                var btn = itemGo.GetComponent<Button>();
                var cols = btn.colors;
                cols.normalColor = new Color(0.18f, 0.20f, 0.27f, 1f);
                cols.highlightedColor = new Color(0.25f, 0.32f, 0.45f, 1f);
                cols.pressedColor = new Color(0.12f, 0.45f, 0.85f, 1f);
                btn.colors = cols;

                var vlg = itemGo.GetComponent<VerticalLayoutGroup>();
                vlg.childControlWidth = true;
                vlg.childControlHeight = true;
                vlg.childForceExpandWidth = true;
                vlg.childForceExpandHeight = false;
                vlg.padding = new RectOffset(10, 10, 8, 8);
                vlg.spacing = 2f;

                var txtGo = new GameObject("TextoItem", typeof(RectTransform), typeof(TextMeshProUGUI));
                txtGo.transform.SetParent(itemGo.transform, false);
                var tmp = txtGo.GetComponent<TextMeshProUGUI>();

                int cantComportamientos = entrada.Comportamientos != null ? entrada.Comportamientos.Count : 0;
                string textoComps = cantComportamientos > 0 ? $" <color=#FFAA55>({cantComportamientos} comportamientos)</color>" : "";
                string contenido = $"<b>[{i + 1}] <color=#55DDFF>{nombreClase}</color></b> <color=#8899AA>#{idElem}</color>{textoComps}\n" +
                                  $"<size=11><color=#CCD0DC>Tipo: {tipoElem} | Capa: {entrada.Elemento.Capa}</color></size>\n" +
                                  $"<size=11><color=#55FF88>▶ Ver stats y seguir con cámara →</color></size>";

                ConfigurarTMP(tmp, contenido, 12, TextAlignmentOptions.TopLeft, Color.white, false);

                btn.onClick.AddListener(() => SeleccionarElemento(idElem));
            }
        }

        private void RefrescarDetalleElemento()
        {
            if (bloqueVistaCelda != null) bloqueVistaCelda.SetActive(false);
            if (bloqueVistaElemento != null) bloqueVistaElemento.SetActive(true);

            if (textoBotonVolver != null)
            {
                textoBotonVolver.text = $"← Volver a celda ({_celdaActual.x}, {_celdaActual.y})";
            }

            bool camSiguiendo = _camaraLogica != null && _camaraLogica.EstaSiguiendo && _camaraLogica.IdElementoSeguido == _idElementoSeleccionado;
            string estadoCam = camSiguiendo
                ? "<color=#55FF88>● Siguiendo con la cámara</color>"
                : "<color=#FFAA55>○ Cámara libre (WASD)</color>";

            if (_traductorMundo != null && _traductorMundo.TryBuscarElementoPorId(_idElementoSeleccionado, out var elem) && elem?.Elemento != null)
            {
                string nombreClase = FormatearNombreTipo(elem.Elemento.Clase);
                int posX = elem.Elemento.Casilla != null ? elem.Elemento.Casilla.X : 0;
                int posY = elem.Elemento.Casilla != null ? elem.Elemento.Casilla.Y : 0;

                if (textoTituloCoordenadas != null)
                {
                    textoTituloCoordenadas.text = $"ELEMENTO <color=#55DDFF>{nombreClase}</color>\n<size=12>ID: #{elem.Elemento.IdElemento}   {estadoCam}</size>";
                }

                // Tarjeta 1: Información General
                if (textoDetalleElementoGeneral != null)
                {
                    var sb = new StringBuilder();
                    sb.AppendLine($"<b>Clase / Nombre:</b> <color=#55DDFF>{nombreClase}</color>");
                    sb.AppendLine($"<b>ID:</b> #{elem.Elemento.IdElemento}");
                    if (!string.IsNullOrEmpty(elem.Elemento.TipoElemento))
                    {
                        sb.AppendLine($"<b>Tipo elemento:</b> <color=#55DDFF>{FormatearNombreTipo(elem.Elemento.TipoElemento)}</color>");
                    }
                    sb.AppendLine($"<b>Posición actual:</b> <color=#55DDFF>({posX}, {posY})</color>");
                    sb.AppendLine($"<b>Capa:</b> {elem.Elemento.Capa}");
                    if (elem.Elemento.Tamanho > 0)
                    {
                        sb.AppendLine($"<b>Tamaño:</b> {elem.Elemento.Tamanho}  |  <b>Rotación:</b> {elem.Elemento.Rotacion}°");
                    }
                    sb.AppendLine($"<b>Cámara:</b> {estadoCam}");
                    textoDetalleElementoGeneral.text = sb.ToString().TrimEnd();
                }

                // Tarjeta 2: Stats y Comportamientos
                if (textoDetalleElementoStats != null)
                {
                    textoDetalleElementoStats.text = FormatearComportamientos(elem.Comportamientos).TrimEnd();
                }
            }
            else
            {
                if (textoTituloCoordenadas != null)
                {
                    textoTituloCoordenadas.text = $"ELEMENTO <color=#FF5555>#{_idElementoSeleccionado}</color>\n<size=12><color=#FFAA55>(No visible)</color></size>";
                }
                if (textoDetalleElementoGeneral != null)
                {
                    textoDetalleElementoGeneral.text = $"<i>El elemento #{_idElementoSeleccionado} ya no se encuentra en el foco visible o ha sido destruido.</i>";
                }
                if (textoDetalleElementoStats != null)
                {
                    textoDetalleElementoStats.text = "<i>Sin datos disponibles</i>";
                }
            }
        }

        private string FormatearComportamientos(Dictionary<string, JObject> comportamientos)
        {
            if (comportamientos == null || comportamientos.Count == 0)
                return "  <i>Sin comportamientos específicos</i>\n";

            var sb = new StringBuilder();
            foreach (var kvp in comportamientos)
            {
                string nombre = kvp.Key.Replace("Comportamiento_", "");
                sb.AppendLine($"  • <b>{nombre}:</b>");
                if (kvp.Value != null)
                {
                    foreach (var prop in kvp.Value.Properties())
                    {
                        sb.AppendLine($"     - {prop.Name}: <color=#55DDFF>{prop.Value}</color>");
                    }
                }
            }
            return sb.ToString();
        }

        private string FormatearAtmosfera(DatosAtmosfera atm)
        {
            if (atm == null)
                return "<i>Sin datos atmosféricos</i>";

            var sb = new StringBuilder();
            float sol = atm.PorcentajeSol;
            if (sol <= 0f && atm.Radiacion > 0f)
            {
                sol = Mathf.Clamp((atm.Radiacion / 1000f) * 100f, 0f, 100f);
            }

            float lluvia = atm.PorcentajeLluvia;
            if (lluvia <= 0f)
            {
                if (atm.Lluvia > 0f)
                    lluvia = Mathf.Clamp(50f + (atm.Lluvia / 0.002f) * 50f, 50f, 100f);
                else if (atm.Nube > 0f)
                    lluvia = Mathf.Clamp((atm.Nube / 1.0e-4f) * 49f, 0f, 49f);
            }

            float tempAireC = atm.TemperaturaAire - 273.15f;
            float tempSueloC = atm.TemperaturaSuelo - 273.15f;
            float presionHpa = atm.Presion / 100f;

            sb.AppendLine($"• <b>Sol actual:</b> <color=#FFEE55>{sol:F1} %</color>");
            sb.AppendLine($"• <b>Lluvia actual:</b> <color=#55DDFF>{lluvia:F1} %</color>");

            sb.AppendLine($"• <b>Temp. Aire:</b> <color=#55DDFF>{tempAireC:F1} °C</color> ({atm.TemperaturaAire:F1} K)");
            sb.AppendLine($"• <b>Temp. Suelo:</b> <color=#55DDFF>{tempSueloC:F1} °C</color> ({atm.TemperaturaSuelo:F1} K)");
            sb.AppendLine($"• <b>Presión:</b> <color=#55DDFF>{presionHpa:F1} hPa</color>");
            if (atm.Viento != null)
            {
                sb.AppendLine($"• <b>Viento:</b> <color=#55DDFF>{atm.Viento.Intensidad:F1} m/s</color> (Dir: {atm.Viento.Direccion?.X:F2}, {atm.Viento.Direccion?.Y:F2})");
            }
            sb.AppendLine($"• <b>Humedad Rel.:</b> <color=#55DDFF>{atm.HumedadRelativa:F1} %</color>");
            sb.AppendLine($"• <b>Humedad Abs.:</b> <color=#55DDFF>{atm.HumedadAbsoluta:F3} kg/m³</color>");
            sb.AppendLine($"• <b>Nubes:</b> <color=#55DDFF>{atm.Nube:F3} kg/m³</color>");
            sb.AppendLine($"• <b>Lluvia:</b> <color=#55DDFF>{atm.Lluvia:F3} kg/m²</color>");
            sb.AppendLine($"• <b>Radiación:</b> <color=#55DDFF>{atm.Radiacion:F1} W/m²</color>");
            return sb.ToString().TrimEnd();
        }

        private void ConstruirUIDinamicaSiEsNecesario()
        {
            var canvas = UnityEngine.Object.FindAnyObjectByType<Canvas>();
            if (canvas == null)
            {
                var canvasGo = new GameObject("Canvas", typeof(Canvas), typeof(CanvasScaler), typeof(GraphicRaycaster));
                canvas = canvasGo.GetComponent<Canvas>();
                canvas.renderMode = RenderMode.ScreenSpaceOverlay;
                var scaler = canvasGo.GetComponent<CanvasScaler>();
                scaler.uiScaleMode = CanvasScaler.ScaleMode.ScaleWithScreenSize;
                scaler.referenceResolution = new Vector2(1920, 1080);
            }

            if (panelRaiz != null && bloqueVistaElemento != null) return;

            if (panelRaiz != null && bloqueVistaElemento == null)
            {
                Destroy(panelRaiz);
                panelRaiz = null;
            }

            // Panel contenedor en la derecha de la pantalla
            var panelGo = new GameObject("OverlayCeldaInfo", typeof(RectTransform), typeof(Image));
            panelGo.transform.SetParent(canvas.transform, false);

            var panelRt = panelGo.GetComponent<RectTransform>();
            panelRt.anchorMin = new Vector2(1f, 0f);
            panelRt.anchorMax = new Vector2(1f, 1f);
            panelRt.pivot = new Vector2(1f, 0.5f);
            panelRt.anchoredPosition = Vector2.zero;
            panelRt.sizeDelta = new Vector2(390f, 0f);

            var panelImg = panelGo.GetComponent<Image>();
            panelImg.color = new Color(0.10f, 0.11f, 0.15f, 0.96f);

            panelRaiz = panelGo;

            // 1. Cabecera superior
            var headerGo = new GameObject("Cabecera", typeof(RectTransform), typeof(Image));
            headerGo.transform.SetParent(panelGo.transform, false);
            var headerRt = headerGo.GetComponent<RectTransform>();
            headerRt.anchorMin = new Vector2(0f, 1f);
            headerRt.anchorMax = new Vector2(1f, 1f);
            headerRt.pivot = new Vector2(0.5f, 1f);
            headerRt.anchoredPosition = Vector2.zero;
            headerRt.sizeDelta = new Vector2(0f, 52f);
            headerGo.GetComponent<Image>().color = new Color(0.16f, 0.18f, 0.24f, 1f);

            // Título de coordenadas / elemento
            var tituloGo = new GameObject("Titulo", typeof(RectTransform), typeof(TextMeshProUGUI));
            tituloGo.transform.SetParent(headerGo.transform, false);
            var tituloRt = tituloGo.GetComponent<RectTransform>();
            tituloRt.anchorMin = Vector2.zero;
            tituloRt.anchorMax = Vector2.one;
            tituloRt.offsetMin = new Vector2(16f, 0f);
            tituloRt.offsetMax = new Vector2(-45f, 0f);
            textoTituloCoordenadas = tituloGo.GetComponent<TextMeshProUGUI>();
            ConfigurarTMP(textoTituloCoordenadas, "CELDA (0, 0)", 17, TextAlignmentOptions.MidlineLeft, Color.white, true);

            // Botón Cerrar [X]
            var btnCerrarGo = new GameObject("BotonCerrar", typeof(RectTransform), typeof(Image), typeof(Button));
            btnCerrarGo.transform.SetParent(headerGo.transform, false);
            var btnCerrarRt = btnCerrarGo.GetComponent<RectTransform>();
            btnCerrarRt.anchorMin = new Vector2(1f, 0.5f);
            btnCerrarRt.anchorMax = new Vector2(1f, 0.5f);
            btnCerrarRt.pivot = new Vector2(1f, 0.5f);
            btnCerrarRt.anchoredPosition = new Vector2(-10f, 0f);
            btnCerrarRt.sizeDelta = new Vector2(30f, 30f);
            btnCerrarGo.GetComponent<Image>().color = new Color(0.24f, 0.26f, 0.33f, 1f);

            var xGo = new GameObject("X", typeof(RectTransform), typeof(TextMeshProUGUI));
            xGo.transform.SetParent(btnCerrarGo.transform, false);
            var xRt = xGo.GetComponent<RectTransform>();
            xRt.anchorMin = Vector2.zero;
            xRt.anchorMax = Vector2.one;
            xRt.offsetMin = Vector2.zero;
            xRt.offsetMax = Vector2.zero;
            var xTmp = xGo.GetComponent<TextMeshProUGUI>();
            ConfigurarTMP(xTmp, "X", 16, TextAlignmentOptions.Center, Color.white, true);

            botonCerrar = btnCerrarGo.GetComponent<Button>();
            botonCerrar.onClick.AddListener(Ocultar);

            // 2. Área desplazable (ScrollView)
            var scrollGo = new GameObject("ScrollView", typeof(RectTransform), typeof(ScrollRect), typeof(RectMask2D));
            scrollGo.transform.SetParent(panelGo.transform, false);
            var scrollRt = scrollGo.GetComponent<RectTransform>();
            scrollRt.anchorMin = Vector2.zero;
            scrollRt.anchorMax = Vector2.one;
            scrollRt.offsetMin = new Vector2(10f, 10f);
            scrollRt.offsetMax = new Vector2(-10f, -58f);

            var scrollRect = scrollGo.GetComponent<ScrollRect>();
            scrollRect.horizontal = false;
            scrollRect.vertical = true;
            scrollRect.movementType = ScrollRect.MovementType.Clamped;

            // Content dentro de ScrollView
            var contentGo = new GameObject("Content", typeof(RectTransform), typeof(VerticalLayoutGroup), typeof(ContentSizeFitter));
            contentGo.transform.SetParent(scrollGo.transform, false);
            var contentRt = contentGo.GetComponent<RectTransform>();
            contentRt.anchorMin = new Vector2(0f, 1f);
            contentRt.anchorMax = new Vector2(1f, 1f);
            contentRt.pivot = new Vector2(0f, 1f);
            contentRt.anchoredPosition = Vector2.zero;
            contentRt.sizeDelta = new Vector2(0f, 300f);

            scrollRect.content = contentRt;

            var vlgContent = contentGo.GetComponent<VerticalLayoutGroup>();
            vlgContent.childControlWidth = true;
            vlgContent.childControlHeight = true;
            vlgContent.childForceExpandWidth = true;
            vlgContent.childForceExpandHeight = false;
            vlgContent.spacing = 14f;
            vlgContent.padding = new RectOffset(4, 4, 8, 12);

            var csfContent = contentGo.GetComponent<ContentSizeFitter>();
            csfContent.verticalFit = ContentSizeFitter.FitMode.PreferredSize;

            // ── VISTA 1: CELDA COMPLETA (Atmósfera -> Suelo -> Elementos) ──
            bloqueVistaCelda = new GameObject("BloqueVistaCelda", typeof(RectTransform), typeof(VerticalLayoutGroup), typeof(ContentSizeFitter));
            bloqueVistaCelda.transform.SetParent(contentGo.transform, false);

            var vlgCelda = bloqueVistaCelda.GetComponent<VerticalLayoutGroup>();
            vlgCelda.childControlWidth = true;
            vlgCelda.childControlHeight = true;
            vlgCelda.childForceExpandWidth = true;
            vlgCelda.childForceExpandHeight = false;
            vlgCelda.spacing = 14f;

            var csfCelda = bloqueVistaCelda.GetComponent<ContentSizeFitter>();
            csfCelda.verticalFit = ContentSizeFitter.FitMode.PreferredSize;

            // Sección 1: Atmósfera (Primero)
            textoSeccionAtmosfera = CrearBloqueSeccion(bloqueVistaCelda.transform, "CONDICIONES ATMOSFÉRICAS", new Color(0.70f, 0.85f, 1f, 1f));

            // Sección 2: Suelo (Segundo)
            textoSeccionSuelo = CrearBloqueSeccion(bloqueVistaCelda.transform, "TERRENO / SUELO", new Color(0.35f, 0.85f, 0.45f, 1f));

            // Sección 3: Elementos (Tercero, tarjeta con contenedor de lista)
            var tarjetaElemGo = new GameObject("Tarjeta_ELEMENTOS", typeof(RectTransform), typeof(Image), typeof(VerticalLayoutGroup), typeof(ContentSizeFitter));
            tarjetaElemGo.transform.SetParent(bloqueVistaCelda.transform, false);
            tarjetaElemGo.GetComponent<Image>().color = new Color(0.14f, 0.15f, 0.20f, 0.95f);

            var vlgElem = tarjetaElemGo.GetComponent<VerticalLayoutGroup>();
            vlgElem.childControlWidth = true;
            vlgElem.childControlHeight = true;
            vlgElem.childForceExpandWidth = true;
            vlgElem.childForceExpandHeight = false;
            vlgElem.padding = new RectOffset(12, 12, 10, 10);
            vlgElem.spacing = 8f;

            var csfElem = tarjetaElemGo.GetComponent<ContentSizeFitter>();
            csfElem.verticalFit = ContentSizeFitter.FitMode.PreferredSize;

            var titElemGo = new GameObject("Titulo", typeof(RectTransform), typeof(TextMeshProUGUI));
            titElemGo.transform.SetParent(tarjetaElemGo.transform, false);
            var titElemTmp = titElemGo.GetComponent<TextMeshProUGUI>();
            ConfigurarTMP(titElemTmp, "ELEMENTOS", 15, TextAlignmentOptions.MidlineLeft, new Color(0.40f, 0.80f, 1f, 1f), true);

            var sepElemGo = new GameObject("Separador", typeof(RectTransform), typeof(Image));
            sepElemGo.transform.SetParent(tarjetaElemGo.transform, false);
            var sepElemRt = sepElemGo.GetComponent<RectTransform>();
            sepElemRt.sizeDelta = new Vector2(0f, 1.5f);
            sepElemGo.GetComponent<Image>().color = new Color(0.40f, 0.80f, 1f, 0.35f);

            var cuerpoElemGo = new GameObject("CuerpoTexto", typeof(RectTransform), typeof(TextMeshProUGUI));
            cuerpoElemGo.transform.SetParent(tarjetaElemGo.transform, false);
            textoSeccionElementos = cuerpoElemGo.GetComponent<TextMeshProUGUI>();
            ConfigurarTMP(textoSeccionElementos, "<i>(Ningún elemento en esta casilla)</i>", 13, TextAlignmentOptions.TopLeft, new Color(0.85f, 0.87f, 0.92f, 1f), false);

            var listaGo = new GameObject("ContenedorListaElementos", typeof(RectTransform), typeof(VerticalLayoutGroup), typeof(ContentSizeFitter));
            listaGo.transform.SetParent(tarjetaElemGo.transform, false);
            contenedorListaElementos = listaGo.transform;

            var vlgLista = listaGo.GetComponent<VerticalLayoutGroup>();
            vlgLista.childControlWidth = true;
            vlgLista.childControlHeight = true;
            vlgLista.childForceExpandWidth = true;
            vlgLista.childForceExpandHeight = false;
            vlgLista.spacing = 6f;

            var csfLista = listaGo.GetComponent<ContentSizeFitter>();
            csfLista.verticalFit = ContentSizeFitter.FitMode.PreferredSize;

            // ── VISTA 2: DETALLE EXCLUSIVO DE ELEMENTO SELECCIONADO ──
            bloqueVistaElemento = new GameObject("BloqueVistaElemento", typeof(RectTransform), typeof(VerticalLayoutGroup), typeof(ContentSizeFitter));
            bloqueVistaElemento.transform.SetParent(contentGo.transform, false);

            var vlgDetalle = bloqueVistaElemento.GetComponent<VerticalLayoutGroup>();
            vlgDetalle.childControlWidth = true;
            vlgDetalle.childControlHeight = true;
            vlgDetalle.childForceExpandWidth = true;
            vlgDetalle.childForceExpandHeight = false;
            vlgDetalle.spacing = 14f;

            var csfDetalle = bloqueVistaElemento.GetComponent<ContentSizeFitter>();
            csfDetalle.verticalFit = ContentSizeFitter.FitMode.PreferredSize;

            // Botón Volver a Celda
            var btnVolverGo = new GameObject("BotonVolverACelda", typeof(RectTransform), typeof(Image), typeof(Button));
            btnVolverGo.transform.SetParent(bloqueVistaElemento.transform, false);
            var btnVolverRt = btnVolverGo.GetComponent<RectTransform>();
            btnVolverRt.sizeDelta = new Vector2(0f, 38f);
            var btnVolverImg = btnVolverGo.GetComponent<Image>();
            btnVolverImg.color = new Color(0.16f, 0.28f, 0.44f, 1f);

            botonVolverACelda = btnVolverGo.GetComponent<Button>();
            var colsVolver = botonVolverACelda.colors;
            colsVolver.normalColor = new Color(0.16f, 0.28f, 0.44f, 1f);
            colsVolver.highlightedColor = new Color(0.20f, 0.38f, 0.60f, 1f);
            colsVolver.pressedColor = new Color(0.10f, 0.20f, 0.35f, 1f);
            botonVolverACelda.colors = colsVolver;
            botonVolverACelda.onClick.AddListener(VolverACelda);

            var txtVolverGo = new GameObject("TextoVolver", typeof(RectTransform), typeof(TextMeshProUGUI));
            txtVolverGo.transform.SetParent(btnVolverGo.transform, false);
            var txtVolverRt = txtVolverGo.GetComponent<RectTransform>();
            txtVolverRt.anchorMin = Vector2.zero;
            txtVolverRt.anchorMax = Vector2.one;
            txtVolverRt.offsetMin = Vector2.zero;
            txtVolverRt.offsetMax = Vector2.zero;
            textoBotonVolver = txtVolverGo.GetComponent<TextMeshProUGUI>();
            ConfigurarTMP(textoBotonVolver, "← Volver a Celda", 13, TextAlignmentOptions.Center, Color.white, true);

            // Tarjetas del elemento
            textoDetalleElementoGeneral = CrearBloqueSeccion(bloqueVistaElemento.transform, "INFORMACIÓN DEL ELEMENTO", new Color(0.40f, 0.80f, 1f, 1f));
            textoDetalleElementoStats = CrearBloqueSeccion(bloqueVistaElemento.transform, "STATS Y COMPORTAMIENTOS", new Color(0.35f, 0.85f, 0.45f, 1f));

            bloqueVistaElemento.SetActive(false);
            panelRaiz.SetActive(false);
        }

        private TMP_Text CrearBloqueSeccion(Transform padre, string titulo, Color colorCabecera)
        {
            var tarjetaGo = new GameObject($"Tarjeta_{titulo}", typeof(RectTransform), typeof(Image), typeof(VerticalLayoutGroup), typeof(ContentSizeFitter));
            tarjetaGo.transform.SetParent(padre, false);
            tarjetaGo.GetComponent<Image>().color = new Color(0.14f, 0.15f, 0.20f, 0.95f);

            var vlg = tarjetaGo.GetComponent<VerticalLayoutGroup>();
            vlg.childControlWidth = true;
            vlg.childControlHeight = true;
            vlg.childForceExpandWidth = true;
            vlg.childForceExpandHeight = false;
            vlg.padding = new RectOffset(12, 12, 10, 10);
            vlg.spacing = 8f;

            var csf = tarjetaGo.GetComponent<ContentSizeFitter>();
            csf.verticalFit = ContentSizeFitter.FitMode.PreferredSize;

            // Título de la tarjeta
            var titGo = new GameObject("Titulo", typeof(RectTransform), typeof(TextMeshProUGUI));
            titGo.transform.SetParent(tarjetaGo.transform, false);
            var titTmp = titGo.GetComponent<TextMeshProUGUI>();
            ConfigurarTMP(titTmp, titulo, 15, TextAlignmentOptions.MidlineLeft, colorCabecera, true);

            // Separador fino
            var sepGo = new GameObject("Separador", typeof(RectTransform), typeof(Image));
            sepGo.transform.SetParent(tarjetaGo.transform, false);
            var sepRt = sepGo.GetComponent<RectTransform>();
            sepRt.sizeDelta = new Vector2(0f, 1.5f);
            sepGo.GetComponent<Image>().color = new Color(colorCabecera.r, colorCabecera.g, colorCabecera.b, 0.35f);

            // Cuerpo de texto
            var cuerpoGo = new GameObject("CuerpoTexto", typeof(RectTransform), typeof(TextMeshProUGUI));
            cuerpoGo.transform.SetParent(tarjetaGo.transform, false);
            var cuerpoTmp = cuerpoGo.GetComponent<TextMeshProUGUI>();
            ConfigurarTMP(cuerpoTmp, "Cargando...", 13, TextAlignmentOptions.TopLeft, new Color(0.85f, 0.87f, 0.92f, 1f), false);

            return cuerpoTmp;
        }

        private void ConfigurarTMP(TMP_Text tmp, string texto, float tamano, TextAlignmentOptions alineacion, Color color, bool negrita)
        {
            tmp.text = texto;
            tmp.fontSize = tamano;
            tmp.alignment = alineacion;
            tmp.color = color;
            if (negrita)
            {
                tmp.fontStyle = FontStyles.Bold;
            }
            tmp.raycastTarget = false;

            if (tmp.font == null)
            {
                var font = Resources.Load<TMP_FontAsset>("Fonts & Materials/LiberationSans SDF");
                if (font != null)
                {
                    tmp.font = font;
                }
            }
        }
    }
}
