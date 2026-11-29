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
    /// seleccionada por clic: suelo, elementos presentes y condiciones atmosféricas.
    /// Se actualiza en tiempo real en cada tick si la celda sigue en el foco visible.
    /// </summary>
    public class CeldaInfoOverlayController : MonoBehaviour
    {
        public static CeldaInfoOverlayController Instance { get; private set; }

        [Header("Referencias UI")]
        [SerializeField] private GameObject panelRaiz;
        [SerializeField] private TMP_Text textoTituloCoordenadas;
        [SerializeField] private TMP_Text textoSeccionSuelo;
        [SerializeField] private TMP_Text textoSeccionElementos;
        [SerializeField] private TMP_Text textoSeccionAtmosfera;
        [SerializeField] private Button botonCerrar;

        public bool IsAbierto => panelRaiz != null && panelRaiz.activeSelf;

        private TraductorMundo _traductorMundo;
        private Vector2Int _celdaActual = Vector2Int.zero;
        private bool _tieneCeldaSeleccionada = false;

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

            // Tecla Escape para cerrar el overlay si está abierto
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
                    Ocultar();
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

        /// <summary>
        /// Muestra el panel con la información de la celda indicada.
        /// </summary>
        public void MostrarCelda(int x, int y)
        {
            _celdaActual = new Vector2Int(x, y);
            _tieneCeldaSeleccionada = true;

            if (panelRaiz != null)
            {
                panelRaiz.SetActive(true);
            }

            RefrescarDatos();
        }

        public void Ocultar()
        {
            _tieneCeldaSeleccionada = false;
            if (panelRaiz != null)
            {
                panelRaiz.SetActive(false);
            }
        }

        public void RefrescarDatos()
        {
            if (!_tieneCeldaSeleccionada || !IsAbierto) return;
            if (_traductorMundo == null) ConectarTraductor();

            int x = _celdaActual.x;
            int y = _celdaActual.y;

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

            // 1. Suelo
            if (textoSeccionSuelo != null)
            {
                if (_traductorMundo != null && _traductorMundo.TryObtenerSuelo(x, y, out var suelo) && suelo?.Elemento != null)
                {
                    var sb = new StringBuilder();
                    sb.AppendLine($"<b>Tipo:</b> <color=#55DDFF>{suelo.Elemento.Clase}</color>");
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

            // 2. Elementos
            if (textoSeccionElementos != null)
            {
                if (_traductorMundo != null && _traductorMundo.TryObtenerElementos(x, y, out var elementos) && elementos != null && elementos.Count > 0)
                {
                    var sb = new StringBuilder();
                    sb.AppendLine($"<b>Total elementos:</b> <color=#55DDFF>{elementos.Count}</color>\n");
                    for (int i = 0; i < elementos.Count; i++)
                    {
                        var e = elementos[i];
                        if (e?.Elemento == null) continue;
                        sb.AppendLine($"<b>[{i + 1}] {e.Elemento.Clase}</b> (#{e.Elemento.IdElemento})");
                        if (!string.IsNullOrEmpty(e.Elemento.TipoElemento))
                        {
                            sb.AppendLine($"   Tipo: {e.Elemento.TipoElemento} | Capa: {e.Elemento.Capa}");
                        }
                        if (e.Elemento.Tamanho > 0)
                        {
                            sb.AppendLine($"   Tamaño: {e.Elemento.Tamanho} | Rotación: {e.Elemento.Rotacion}°");
                        }
                        if (e.Comportamientos != null && e.Comportamientos.Count > 0)
                        {
                            sb.Append(FormatearComportamientos(e.Comportamientos));
                        }
                        sb.AppendLine();
                    }
                    textoSeccionElementos.text = sb.ToString().TrimEnd();
                }
                else
                {
                    textoSeccionElementos.text = "<i>(Ningún elemento en esta casilla)</i>";
                }
            }

            // 3. Atmósfera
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
        }

        private string FormatearComportamientos(Dictionary<string, JObject> comportamientos)
        {
            if (comportamientos == null || comportamientos.Count == 0)
                return "  <i>Sin comportamientos</i>\n";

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

            if (panelRaiz != null) return;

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
            headerRt.sizeDelta = new Vector2(0f, 48f);
            headerGo.GetComponent<Image>().color = new Color(0.16f, 0.18f, 0.24f, 1f);

            // Título de coordenadas
            var tituloGo = new GameObject("Titulo", typeof(RectTransform), typeof(TextMeshProUGUI));
            tituloGo.transform.SetParent(headerGo.transform, false);
            var tituloRt = tituloGo.GetComponent<RectTransform>();
            tituloRt.anchorMin = Vector2.zero;
            tituloRt.anchorMax = Vector2.one;
            tituloRt.offsetMin = new Vector2(16f, 0f);
            tituloRt.offsetMax = new Vector2(-45f, 0f);
            textoTituloCoordenadas = tituloGo.GetComponent<TextMeshProUGUI>();
            ConfigurarTMP(textoTituloCoordenadas, "CELDA (0, 0)", 18, TextAlignmentOptions.MidlineLeft, Color.white, true);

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
            scrollRt.offsetMax = new Vector2(-10f, -54f);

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

            var vlg = contentGo.GetComponent<VerticalLayoutGroup>();
            vlg.childControlWidth = true;
            vlg.childControlHeight = true;
            vlg.childForceExpandWidth = true;
            vlg.childForceExpandHeight = false;
            vlg.spacing = 14f;
            vlg.padding = new RectOffset(4, 4, 8, 12);

            var csf = contentGo.GetComponent<ContentSizeFitter>();
            csf.verticalFit = ContentSizeFitter.FitMode.PreferredSize;

            // Sección 1: Suelo
            textoSeccionSuelo = CrearBloqueSeccion(contentGo.transform, "TERRENO / SUELO", new Color(0.35f, 0.85f, 0.45f, 1f));

            // Sección 2: Elementos
            textoSeccionElementos = CrearBloqueSeccion(contentGo.transform, "ELEMENTOS", new Color(0.40f, 0.80f, 1f, 1f));

            // Sección 3: Atmósfera
            textoSeccionAtmosfera = CrearBloqueSeccion(contentGo.transform, "CONDICIONES ATMOSFÉRICAS", new Color(0.70f, 0.85f, 1f, 1f));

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
