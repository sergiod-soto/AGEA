// Assets/Scripts/HUD/MenuOpciones/MenuOpcionesController.cs
using System;
using UnityEngine;
using UnityEngine.UI;
using TMPro;
#if ENABLE_INPUT_SYSTEM
using UnityEngine.InputSystem;
#endif
using ComunicacionRemota;
using GestorMundo;
using Google.Protobuf;
using Assets.Scripts.Core.Logica.Foco;

namespace Assets.Scripts.HUD.MenuOpciones
{
    /// <summary>
    /// Controlador del menú de opciones dentro del juego.
    /// 
    /// Dispone de:
    /// - Un botón cuadrado con icono de engranaje en la esquina superior izquierda.
    /// - Un panel de menú con información del tick actual y selector de velocidad
    ///   de simulación (1x, 2x, 5x, 10x y MÁXIMA velocidad).
    /// - Modal central de procesamiento con rueda girando al activar la máxima
    ///   velocidad, que al cerrarse restablece la velocidad normal (1s/s).
    /// </summary>
    public class MenuOpcionesController : MonoBehaviour
    {
        public static MenuOpcionesController Instance { get; private set; }

        [Header("Referencias UI Menú")]
        [SerializeField] private Button botonEngranaje;
        [SerializeField] private GameObject panelMenu;
        [SerializeField] private TMP_Text textoTick;
        [SerializeField] private Button botonCerrar;
        [SerializeField] private TMP_Text textoDescripcionVelocidad;

        [Header("Modal Máxima Velocidad")]
        [SerializeField] private GameObject modalMaxVelocidad;
        [SerializeField] private RectTransform ruedaTransform;
        [SerializeField] private TMP_Text textoMaxVelStats;
        [SerializeField] private Button botonDetenerMaxVel;
        [SerializeField] private Button botonCerrarMaxVel;

        [Header("Icono")]
        [SerializeField] private Sprite spriteEngranaje;

        public bool IsMenuAbierto => panelMenu != null && panelMenu.activeSelf;
        public bool IsModalMaxVelocidadAbierto => modalMaxVelocidad != null && modalMaxVelocidad.activeSelf;

        private IFocoStream _focoStream;
        private long _ultimoTick = 0;
        private int _velocidadActual = 1;

        private readonly int[] _velocidades = new int[] { 1, 2, 5, 10, 0 };
        private readonly string[] _etiquetasVelocidades = new string[] { "1x", "2x", "5x", "10x", "MAX" };
        private Button[] _botonesVelocidades;
        private Image[] _imagenesBotones;
        private TMP_Text[] _textosBotones;

        private static Sprite _spriteRuedaProcesando;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
        private static void AutoInicializar()
        {
            if (UnityEngine.Object.FindAnyObjectByType<MenuOpcionesController>() == null)
            {
                var go = new GameObject("MenuOpcionesController", typeof(MenuOpcionesController));
                UnityEngine.Object.DontDestroyOnLoad(go);
            }
        }

#if UNITY_EDITOR
        [UnityEditor.MenuItem("AGEA/Configurar Menú de Opciones en Escena")]
        public static void ConfigurarEnEscenaEditor()
        {
            var controller = UnityEngine.Object.FindAnyObjectByType<MenuOpcionesController>();
            if (controller == null)
            {
                var go = new GameObject("MenuOpcionesController", typeof(MenuOpcionesController));
                controller = go.GetComponent<MenuOpcionesController>();
            }
            controller.ConstruirUIDinamicaSiEsNecesario();
            UnityEditor.EditorUtility.SetDirty(controller.gameObject);
            Debug.Log("[MenuOpcionesController] Menú de opciones configurado en la escena correctamente.");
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
            ConectarFocoStream();
            ActualizarBotonesVelocidad();
        }

        private void OnDestroy()
        {
            if (_focoStream != null)
            {
                _focoStream.OnActualizacionRecibida -= ManejarActualizacionFoco;
            }
        }

        private void Update()
        {
            if (_focoStream == null)
            {
                ConectarFocoStream();
            }

            // Detección de la tecla Escape
            bool escapePresionado = false;

#if ENABLE_INPUT_SYSTEM
            if (Keyboard.current != null && Keyboard.current.escapeKey.wasPressedThisFrame)
            {
                escapePresionado = true;
            }
#endif

#if ENABLE_LEGACY_INPUT_MANAGER
            if (Input.GetKeyDown(KeyCode.Escape))
            {
                escapePresionado = true;
            }
#endif

            if (escapePresionado)
            {
                if (IsModalMaxVelocidadAbierto)
                {
                    CerrarModalMaxVelocidad();
                    return;
                }
                else if (IsMenuAbierto)
                {
                    CerrarMenu();
                    return;
                }
            }

            // Animación de la rueda girando mientras está abierta la máxima velocidad
            if (IsModalMaxVelocidadAbierto)
            {
                if (ruedaTransform != null)
                {
                    ruedaTransform.Rotate(0f, 0f, -320f * Time.unscaledDeltaTime);
                }
                ActualizarTextoMaxVelStats();
            }
        }

        public void AlternarMenu()
        {
            if (IsMenuAbierto)
            {
                CerrarMenu();
            }
            else
            {
                AbrirMenu();
            }
        }

        public void AbrirMenu()
        {
            if (panelMenu != null)
            {
                panelMenu.SetActive(true);
                if (_focoStream != null && _focoStream.TickActual > 0)
                {
                    _ultimoTick = _focoStream.TickActual;
                }
                ActualizarTextoTick();
                ActualizarBotonesVelocidad();
            }
        }

        public void CerrarMenu()
        {
            if (panelMenu != null)
            {
                panelMenu.SetActive(false);
            }
        }

        public void MostrarModalMaxVelocidad(bool mostrar)
        {
            if (modalMaxVelocidad != null)
            {
                modalMaxVelocidad.SetActive(mostrar);
                if (mostrar)
                {
                    ActualizarTextoMaxVelStats();
                }
            }
        }

        public void CerrarModalMaxVelocidad()
        {
            MostrarModalMaxVelocidad(false);
            CambiarVelocidadSimulacion(1); // Restablece a 1s simulado por segundo real
        }

        public async void CambiarVelocidadSimulacion(int ticksPorSegundo)
        {
            _velocidadActual = ticksPorSegundo;
            ActualizarBotonesVelocidad();

            try
            {
                if (ServiceLocator.Instance != null && ServiceLocator.Instance.TryGet<IConexionGrpc>(out var conexion))
                {
                    var setRateReq = new SetTickRateRequest { TicksPerSecond = ticksPorSegundo };
                    var request = new EjecutarRequest
                    {
                        Componente = ComponenteDestino.GestorMundo,
                        Operacion = "SetTickRate",
                        Payload = setRateReq.ToByteString()
                    };
                    await conexion.Stub.EjecutarAsync(request);
                }
            }
            catch (Exception ex)
            {
                Debug.LogWarning($"[MenuOpcionesController] Error al cambiar velocidad de simulación a {ticksPorSegundo}: {ex.Message}");
            }

            if (ticksPorSegundo == 0)
            {
                // Máxima velocidad: cerrar menú de opciones y mostrar modal con rueda giratoria
                CerrarMenu();
                MostrarModalMaxVelocidad(true);
            }
        }

        private void ActualizarBotonesVelocidad()
        {
            if (_botonesVelocidades == null || _imagenesBotones == null) return;

            for (int i = 0; i < _velocidades.Length; i++)
            {
                bool esActivo = (_velocidades[i] == _velocidadActual);
                if (_imagenesBotones[i] != null)
                {
                    _imagenesBotones[i].color = esActivo
                        ? new Color(0.12f, 0.55f, 0.95f, 1f)
                        : new Color(0.18f, 0.20f, 0.26f, 1f);
                }
                if (_textosBotones != null && _textosBotones[i] != null)
                {
                    _textosBotones[i].color = esActivo ? Color.white : new Color(0.70f, 0.74f, 0.82f, 1f);
                    _textosBotones[i].fontStyle = esActivo ? FontStyles.Bold : FontStyles.Normal;
                }
            }

            if (textoDescripcionVelocidad != null)
            {
                string desc;
                if (_velocidadActual == 0)
                    desc = "Máxima velocidad posible (sin límite de tiempo)";
                else if (_velocidadActual == 1)
                    desc = "1 segundo simulado por segundo real (1x)";
                else
                    desc = $"{_velocidadActual} segundos simulados por segundo real ({_velocidadActual}x)";

                textoDescripcionVelocidad.text = $"Velocidad activa: <color=#55DDFF><b>{desc}</b></color>";
            }
        }

        private void ConectarFocoStream()
        {
            if (_focoStream != null) return;

            if (ServiceLocator.Instance != null && ServiceLocator.Instance.TryGet<IFocoStream>(out var stream))
            {
                _focoStream = stream;
                _focoStream.OnActualizacionRecibida += ManejarActualizacionFoco;
                _ultimoTick = _focoStream.TickActual;
                ActualizarTextoTick();
            }
        }

        private void ManejarActualizacionFoco(ActualizacionFoco actualizacion)
        {
            _ultimoTick = actualizacion.TickActual;
            if (IsMenuAbierto)
            {
                ActualizarTextoTick();
            }
            if (IsModalMaxVelocidadAbierto)
            {
                ActualizarTextoMaxVelStats();
            }
        }

        private void ActualizarTextoTick()
        {
            if (textoTick != null)
            {
                textoTick.text = $"Tick actual: <b>{_ultimoTick:N0}</b>";
            }
        }

        private void ActualizarTextoMaxVelStats()
        {
            if (textoMaxVelStats == null) return;

            string tiempoInfo = "";
            var traductor = UnityEngine.Object.FindAnyObjectByType<TraductorMundo>();
            if (traductor?.TiempoActual != null)
            {
                var t = traductor.TiempoActual;
                tiempoInfo = $"Día {t.Dia}  •  {t.Hora:D2}:{t.Minuto:D2}:{t.Segundo:D2}";
            }
            else
            {
                long totalSeg = Math.Max(0, _ultimoTick);
                int dia = (int)(totalSeg / 86400) + 1;
                long segDia = totalSeg % 86400;
                int hora = (int)(segDia / 3600);
                int minuto = (int)((segDia % 3600) / 60);
                int segundo = (int)(segDia % 60);
                tiempoInfo = $"Día {dia}  •  {hora:D2}:{minuto:D2}:{segundo:D2}";
            }

            textoMaxVelStats.text = $"Tick: <b><color=#FFFFFF>{_ultimoTick:N0}</color></b>\n<size=13><color=#88CCFF>{tiempoInfo}</color></size>";
        }

        private static Sprite ObtenerSpriteRueda()
        {
            if (_spriteRuedaProcesando != null) return _spriteRuedaProcesando;

            int width = 64;
            int height = 64;
            var tex = new Texture2D(width, height, TextureFormat.RGBA32, false);
            tex.filterMode = FilterMode.Bilinear;
            tex.wrapMode = TextureWrapMode.Clamp;

            float cx = 31.5f;
            float cy = 31.5f;
            int numSpokes = 6;
            float spokeWidthRad = 0.28f;

            Color solid = new Color(0.35f, 0.85f, 1f, 1f);
            Color clear = new Color(0f, 0f, 0f, 0f);

            for (int y = 0; y < height; y++)
            {
                for (int x = 0; x < width; x++)
                {
                    float dx = x - cx;
                    float dy = y - cy;
                    float r = Mathf.Sqrt(dx * dx + dy * dy);
                    float angle = Mathf.Atan2(dy, dx);
                    if (angle < 0) angle += 2f * Mathf.PI;

                    bool isSolid = false;
                    if (r >= 21f && r <= 27f)
                    {
                        isSolid = true;
                    }
                    else if (r <= 7f)
                    {
                        isSolid = true;
                    }
                    else if (r > 7f && r < 21f)
                    {
                        float spokeAngle = angle % ((2f * Mathf.PI) / numSpokes);
                        if (spokeAngle > (Mathf.PI / numSpokes))
                        {
                            spokeAngle = ((2f * Mathf.PI) / numSpokes) - spokeAngle;
                        }
                        if (spokeAngle < spokeWidthRad * (7f / r))
                        {
                            isSolid = true;
                        }
                    }

                    tex.SetPixel(x, y, isSolid ? solid : clear);
                }
            }

            tex.Apply();
            _spriteRuedaProcesando = Sprite.Create(tex, new Rect(0, 0, width, height), new Vector2(0.5f, 0.5f), 100f);
            return _spriteRuedaProcesando;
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

            if (UnityEngine.Object.FindAnyObjectByType<UnityEngine.EventSystems.EventSystem>() == null)
            {
                var esGo = new GameObject("EventSystem", typeof(UnityEngine.EventSystems.EventSystem));
#if ENABLE_INPUT_SYSTEM
                esGo.AddComponent<UnityEngine.InputSystem.UI.InputSystemUIInputModule>();
#elif ENABLE_LEGACY_INPUT_MANAGER
                esGo.AddComponent<UnityEngine.EventSystems.StandaloneInputModule>();
#endif
            }

            // 1. Botón cuadrado con engranaje
            if (botonEngranaje == null)
            {
                var btnGo = new GameObject("BotonOpcionesEngranaje", typeof(RectTransform), typeof(Image), typeof(Button));
                btnGo.transform.SetParent(canvas.transform, false);

                var rt = btnGo.GetComponent<RectTransform>();
                rt.anchorMin = new Vector2(0f, 1f);
                rt.anchorMax = new Vector2(0f, 1f);
                rt.pivot = new Vector2(0f, 1f);
                rt.anchoredPosition = new Vector2(20f, -20f);
                rt.sizeDelta = new Vector2(48f, 48f);

                var img = btnGo.GetComponent<Image>();
                img.color = new Color(0.18f, 0.19f, 0.24f, 0.95f);

                botonEngranaje = btnGo.GetComponent<Button>();
                var colors = botonEngranaje.colors;
                colors.normalColor = new Color(0.18f, 0.19f, 0.24f, 0.95f);
                colors.highlightedColor = new Color(0.28f, 0.32f, 0.42f, 1f);
                colors.pressedColor = new Color(0.12f, 0.13f, 0.16f, 1f);
                colors.selectedColor = colors.normalColor;
                botonEngranaje.colors = colors;

                var iconGo = new GameObject("Icono", typeof(RectTransform), typeof(Image));
                iconGo.transform.SetParent(btnGo.transform, false);
                var iconRt = iconGo.GetComponent<RectTransform>();
                iconRt.anchorMin = new Vector2(0.15f, 0.15f);
                iconRt.anchorMax = new Vector2(0.85f, 0.85f);
                iconRt.offsetMin = Vector2.zero;
                iconRt.offsetMax = Vector2.zero;

                var iconImg = iconGo.GetComponent<Image>();
                if (spriteEngranaje == null)
                {
                    spriteEngranaje = Resources.Load<Sprite>("Icons/engranaje");
                }
                iconImg.sprite = spriteEngranaje;
                iconImg.color = Color.white;
                iconImg.raycastTarget = false;
            }

            botonEngranaje.onClick.RemoveAllListeners();
            botonEngranaje.onClick.AddListener(AlternarMenu);

            // 2. Panel Menú de Opciones
            if (panelMenu == null)
            {
                var panelGo = new GameObject("PanelMenuOpciones", typeof(RectTransform), typeof(Image));
                panelGo.transform.SetParent(canvas.transform, false);

                var panelRt = panelGo.GetComponent<RectTransform>();
                panelRt.anchorMin = new Vector2(0.5f, 0.5f);
                panelRt.anchorMax = new Vector2(0.5f, 0.5f);
                panelRt.pivot = new Vector2(0.5f, 0.5f);
                panelRt.anchoredPosition = Vector2.zero;
                panelRt.sizeDelta = new Vector2(460f, 360f);

                var panelImg = panelGo.GetComponent<Image>();
                panelImg.color = new Color(0.12f, 0.13f, 0.17f, 0.98f);

                panelMenu = panelGo;

                // Barra de cabecera
                var headerGo = new GameObject("Cabecera", typeof(RectTransform), typeof(Image));
                headerGo.transform.SetParent(panelGo.transform, false);
                var headerRt = headerGo.GetComponent<RectTransform>();
                headerRt.anchorMin = new Vector2(0f, 1f);
                headerRt.anchorMax = new Vector2(1f, 1f);
                headerRt.pivot = new Vector2(0.5f, 1f);
                headerRt.anchoredPosition = Vector2.zero;
                headerRt.sizeDelta = new Vector2(0f, 44f);
                headerGo.GetComponent<Image>().color = new Color(0.18f, 0.20f, 0.26f, 1f);

                // Título
                var tituloGo = new GameObject("Titulo", typeof(RectTransform), typeof(TextMeshProUGUI));
                tituloGo.transform.SetParent(headerGo.transform, false);
                var tituloRt = tituloGo.GetComponent<RectTransform>();
                tituloRt.anchorMin = Vector2.zero;
                tituloRt.anchorMax = Vector2.one;
                tituloRt.offsetMin = new Vector2(16f, 0f);
                tituloRt.offsetMax = new Vector2(-45f, 0f);
                var tituloTmp = tituloGo.GetComponent<TextMeshProUGUI>();
                ConfigurarTMP(tituloTmp, "OPCIONES", 18, TextAlignmentOptions.MidlineLeft, Color.white, true);

                // Botón Cerrar [X]
                var btnCerrarGo = new GameObject("BotonCerrar", typeof(RectTransform), typeof(Image), typeof(Button));
                btnCerrarGo.transform.SetParent(headerGo.transform, false);
                var btnCerrarRt = btnCerrarGo.GetComponent<RectTransform>();
                btnCerrarRt.anchorMin = new Vector2(1f, 0.5f);
                btnCerrarRt.anchorMax = new Vector2(1f, 0.5f);
                btnCerrarRt.pivot = new Vector2(1f, 0.5f);
                btnCerrarRt.anchoredPosition = new Vector2(-8f, 0f);
                btnCerrarRt.sizeDelta = new Vector2(28f, 28f);
                btnCerrarGo.GetComponent<Image>().color = new Color(0.24f, 0.26f, 0.32f, 1f);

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
                botonCerrar.onClick.AddListener(CerrarMenu);

                // 2.1 Caja del tick actual
                var cajaTickGo = new GameObject("CajaTick", typeof(RectTransform), typeof(Image));
                cajaTickGo.transform.SetParent(panelGo.transform, false);
                var cajaTickRt = cajaTickGo.GetComponent<RectTransform>();
                cajaTickRt.anchorMin = new Vector2(0.06f, 0.67f);
                cajaTickRt.anchorMax = new Vector2(0.94f, 0.84f);
                cajaTickRt.offsetMin = Vector2.zero;
                cajaTickRt.offsetMax = Vector2.zero;
                cajaTickGo.GetComponent<Image>().color = new Color(0.16f, 0.18f, 0.23f, 0.95f);

                var textoTickGo = new GameObject("TextoTick", typeof(RectTransform), typeof(TextMeshProUGUI));
                textoTickGo.transform.SetParent(cajaTickGo.transform, false);
                var textoTickRt = textoTickGo.GetComponent<RectTransform>();
                textoTickRt.anchorMin = Vector2.zero;
                textoTickRt.anchorMax = Vector2.one;
                textoTickRt.offsetMin = Vector2.zero;
                textoTickRt.offsetMax = Vector2.zero;
                textoTick = textoTickGo.GetComponent<TextMeshProUGUI>();
                ConfigurarTMP(textoTick, $"Tick actual: {_ultimoTick:N0}", 19, TextAlignmentOptions.Center, new Color(0.40f, 0.85f, 1f, 1f), true);

                // 2.2 Título sección Velocidad
                var tituloVelGo = new GameObject("TituloVelocidad", typeof(RectTransform), typeof(TextMeshProUGUI));
                tituloVelGo.transform.SetParent(panelGo.transform, false);
                var tituloVelRt = tituloVelGo.GetComponent<RectTransform>();
                tituloVelRt.anchorMin = new Vector2(0.06f, 0.55f);
                tituloVelRt.anchorMax = new Vector2(0.94f, 0.64f);
                tituloVelRt.offsetMin = Vector2.zero;
                tituloVelRt.offsetMax = Vector2.zero;
                var tituloVelTmp = tituloVelGo.GetComponent<TextMeshProUGUI>();
                ConfigurarTMP(tituloVelTmp, "VELOCIDAD DE SIMULACIÓN", 13, TextAlignmentOptions.MidlineLeft, new Color(0.85f, 0.88f, 0.95f, 1f), true);

                // 2.3 Fila de botones de velocidad
                var filaVelGo = new GameObject("FilaBotonesVelocidad", typeof(RectTransform), typeof(HorizontalLayoutGroup));
                filaVelGo.transform.SetParent(panelGo.transform, false);
                var filaVelRt = filaVelGo.GetComponent<RectTransform>();
                filaVelRt.anchorMin = new Vector2(0.06f, 0.38f);
                filaVelRt.anchorMax = new Vector2(0.94f, 0.53f);
                filaVelRt.offsetMin = Vector2.zero;
                filaVelRt.offsetMax = Vector2.zero;

                var hlg = filaVelGo.GetComponent<HorizontalLayoutGroup>();
                hlg.spacing = 8f;
                hlg.childControlWidth = true;
                hlg.childControlHeight = true;
                hlg.childForceExpandWidth = true;
                hlg.childForceExpandHeight = true;

                _botonesVelocidades = new Button[_velocidades.Length];
                _imagenesBotones = new Image[_velocidades.Length];
                _textosBotones = new TMP_Text[_velocidades.Length];

                for (int i = 0; i < _velocidades.Length; i++)
                {
                    int v = _velocidades[i];
                    string etiqueta = _etiquetasVelocidades[i];

                    var btnVelGo = new GameObject($"BotonVel_{etiqueta}", typeof(RectTransform), typeof(Image), typeof(Button));
                    btnVelGo.transform.SetParent(filaVelGo.transform, false);

                    var btnImg = btnVelGo.GetComponent<Image>();
                    btnImg.color = (v == _velocidadActual) ? new Color(0.12f, 0.55f, 0.95f, 1f) : new Color(0.18f, 0.20f, 0.26f, 1f);

                    var btnComp = btnVelGo.GetComponent<Button>();
                    btnComp.onClick.AddListener(() => CambiarVelocidadSimulacion(v));

                    var txtBtnGo = new GameObject("Texto", typeof(RectTransform), typeof(TextMeshProUGUI));
                    txtBtnGo.transform.SetParent(btnVelGo.transform, false);
                    var txtBtnRt = txtBtnGo.GetComponent<RectTransform>();
                    txtBtnRt.anchorMin = Vector2.zero;
                    txtBtnRt.anchorMax = Vector2.one;
                    txtBtnRt.offsetMin = Vector2.zero;
                    txtBtnRt.offsetMax = Vector2.zero;
                    var txtBtnTmp = txtBtnGo.GetComponent<TextMeshProUGUI>();
                    ConfigurarTMP(txtBtnTmp, etiqueta, 15, TextAlignmentOptions.Center, Color.white, v == _velocidadActual);

                    _botonesVelocidades[i] = btnComp;
                    _imagenesBotones[i] = btnImg;
                    _textosBotones[i] = txtBtnTmp;
                }

                // 2.4 Descripción velocidad
                var descVelGo = new GameObject("TextoDescripcionVelocidad", typeof(RectTransform), typeof(TextMeshProUGUI));
                descVelGo.transform.SetParent(panelGo.transform, false);
                var descVelRt = descVelGo.GetComponent<RectTransform>();
                descVelRt.anchorMin = new Vector2(0.06f, 0.24f);
                descVelRt.anchorMax = new Vector2(0.94f, 0.35f);
                descVelRt.offsetMin = Vector2.zero;
                descVelRt.offsetMax = Vector2.zero;
                textoDescripcionVelocidad = descVelGo.GetComponent<TextMeshProUGUI>();
                ConfigurarTMP(textoDescripcionVelocidad, "Velocidad activa: 1 segundo simulado por segundo real (1x)", 12, TextAlignmentOptions.Center, new Color(0.60f, 0.65f, 0.75f, 1f), false);

                // 2.5 Texto de ayuda inferior
                var ayudaGo = new GameObject("TextoAyuda", typeof(RectTransform), typeof(TextMeshProUGUI));
                ayudaGo.transform.SetParent(panelGo.transform, false);
                var ayudaRt = ayudaGo.GetComponent<RectTransform>();
                ayudaRt.anchorMin = new Vector2(0.06f, 0.05f);
                ayudaRt.anchorMax = new Vector2(0.94f, 0.18f);
                ayudaRt.offsetMin = Vector2.zero;
                ayudaRt.offsetMax = Vector2.zero;
                var ayudaTmp = ayudaGo.GetComponent<TextMeshProUGUI>();
                ConfigurarTMP(ayudaTmp, "Presiona Escape o el botón para cerrar", 13, TextAlignmentOptions.Center, new Color(0.55f, 0.58f, 0.65f, 0.85f), false);

                panelMenu.SetActive(false);
            }

            // 3. Modal Máxima Velocidad
            if (modalMaxVelocidad == null)
            {
                var modalGo = new GameObject("ModalMaxVelocidad", typeof(RectTransform), typeof(Image));
                modalGo.transform.SetParent(canvas.transform, false);

                var modalRt = modalGo.GetComponent<RectTransform>();
                modalRt.anchorMin = new Vector2(0.5f, 0.5f);
                modalRt.anchorMax = new Vector2(0.5f, 0.5f);
                modalRt.pivot = new Vector2(0.5f, 0.5f);
                modalRt.anchoredPosition = Vector2.zero;
                modalRt.sizeDelta = new Vector2(400f, 310f);

                var modalImg = modalGo.GetComponent<Image>();
                modalImg.color = new Color(0.10f, 0.12f, 0.16f, 0.98f);

                modalMaxVelocidad = modalGo;

                // Barra superior de acento cian
                var barraAcentoGo = new GameObject("BarraAcento", typeof(RectTransform), typeof(Image));
                barraAcentoGo.transform.SetParent(modalGo.transform, false);
                var barraRt = barraAcentoGo.GetComponent<RectTransform>();
                barraRt.anchorMin = new Vector2(0f, 1f);
                barraRt.anchorMax = new Vector2(1f, 1f);
                barraRt.pivot = new Vector2(0.5f, 1f);
                barraRt.anchoredPosition = Vector2.zero;
                barraRt.sizeDelta = new Vector2(0f, 4f);
                barraAcentoGo.GetComponent<Image>().color = new Color(0.20f, 0.75f, 1f, 1f);

                // Botón Cerrar [X] en esquina superior derecha
                var btnCerrarModalGo = new GameObject("BotonCerrarModal", typeof(RectTransform), typeof(Image), typeof(Button));
                btnCerrarModalGo.transform.SetParent(modalGo.transform, false);
                var btnCerrarRt = btnCerrarModalGo.GetComponent<RectTransform>();
                btnCerrarRt.anchorMin = new Vector2(1f, 1f);
                btnCerrarRt.anchorMax = new Vector2(1f, 1f);
                btnCerrarRt.pivot = new Vector2(1f, 1f);
                btnCerrarRt.anchoredPosition = new Vector2(-8f, -8f);
                btnCerrarRt.sizeDelta = new Vector2(28f, 28f);
                btnCerrarModalGo.GetComponent<Image>().color = new Color(0.20f, 0.22f, 0.28f, 1f);

                var xModalGo = new GameObject("X", typeof(RectTransform), typeof(TextMeshProUGUI));
                xModalGo.transform.SetParent(btnCerrarModalGo.transform, false);
                var xRt = xModalGo.GetComponent<RectTransform>();
                xRt.anchorMin = Vector2.zero;
                xRt.anchorMax = Vector2.one;
                xRt.offsetMin = Vector2.zero;
                xRt.offsetMax = Vector2.zero;
                var xTmp = xModalGo.GetComponent<TextMeshProUGUI>();
                ConfigurarTMP(xTmp, "X", 16, TextAlignmentOptions.Center, Color.white, true);

                botonCerrarMaxVel = btnCerrarModalGo.GetComponent<Button>();
                botonCerrarMaxVel.onClick.AddListener(CerrarModalMaxVelocidad);

                // Título
                var tituloModalGo = new GameObject("TituloModal", typeof(RectTransform), typeof(TextMeshProUGUI));
                tituloModalGo.transform.SetParent(modalGo.transform, false);
                var tituloModalRt = tituloModalGo.GetComponent<RectTransform>();
                tituloModalRt.anchorMin = new Vector2(0.05f, 0.78f);
                tituloModalRt.anchorMax = new Vector2(0.95f, 0.94f);
                tituloModalRt.offsetMin = Vector2.zero;
                tituloModalRt.offsetMax = Vector2.zero;
                var tituloModalTmp = tituloModalGo.GetComponent<TextMeshProUGUI>();
                ConfigurarTMP(tituloModalTmp, "PROCESANDO SIMULACIÓN", 17f, TextAlignmentOptions.Center, Color.white, true);

                // Subtítulo
                var subModalGo = new GameObject("SubtituloModal", typeof(RectTransform), typeof(TextMeshProUGUI));
                subModalGo.transform.SetParent(modalGo.transform, false);
                var subModalRt = subModalGo.GetComponent<RectTransform>();
                subModalRt.anchorMin = new Vector2(0.05f, 0.67f);
                subModalRt.anchorMax = new Vector2(0.95f, 0.77f);
                subModalRt.offsetMin = Vector2.zero;
                subModalRt.offsetMax = Vector2.zero;
                var subModalTmp = subModalGo.GetComponent<TextMeshProUGUI>();
                ConfigurarTMP(subModalTmp, "Máxima velocidad activa", 13f, TextAlignmentOptions.Center, new Color(0.35f, 0.85f, 1f, 1f), false);

                // Rueda giratoria
                var ruedaGo = new GameObject("RuedaGiratoria", typeof(RectTransform), typeof(Image));
                ruedaGo.transform.SetParent(modalGo.transform, false);
                var ruedaRt = ruedaGo.GetComponent<RectTransform>();
                ruedaRt.anchorMin = new Vector2(0.5f, 0.50f);
                ruedaRt.anchorMax = new Vector2(0.5f, 0.50f);
                ruedaRt.pivot = new Vector2(0.5f, 0.5f);
                ruedaRt.anchoredPosition = Vector2.zero;
                ruedaRt.sizeDelta = new Vector2(60f, 60f);

                var ruedaImg = ruedaGo.GetComponent<Image>();
                ruedaImg.sprite = ObtenerSpriteRueda();
                ruedaImg.color = Color.white;
                ruedaImg.raycastTarget = false;
                ruedaTransform = ruedaRt;

                // Estadísticas en vivo (tick / tiempo)
                var statsGo = new GameObject("TextoStats", typeof(RectTransform), typeof(TextMeshProUGUI));
                statsGo.transform.SetParent(modalGo.transform, false);
                var statsRt = statsGo.GetComponent<RectTransform>();
                statsRt.anchorMin = new Vector2(0.05f, 0.22f);
                statsRt.anchorMax = new Vector2(0.95f, 0.38f);
                statsRt.offsetMin = Vector2.zero;
                statsRt.offsetMax = Vector2.zero;
                var statsTmp = statsGo.GetComponent<TextMeshProUGUI>();
                ConfigurarTMP(statsTmp, "Tick: 0", 15f, TextAlignmentOptions.Center, Color.white, false);
                textoMaxVelStats = statsTmp;

                // Botón Detener / Volver a 1x
                var btnDetenerGo = new GameObject("BotonDetener", typeof(RectTransform), typeof(Image), typeof(Button));
                btnDetenerGo.transform.SetParent(modalGo.transform, false);
                var btnDetenerRt = btnDetenerGo.GetComponent<RectTransform>();
                btnDetenerRt.anchorMin = new Vector2(0.12f, 0.06f);
                btnDetenerRt.anchorMax = new Vector2(0.88f, 0.19f);
                btnDetenerRt.offsetMin = Vector2.zero;
                btnDetenerRt.offsetMax = Vector2.zero;
                btnDetenerGo.GetComponent<Image>().color = new Color(0.20f, 0.24f, 0.32f, 1f);

                var textoBtnGo = new GameObject("TextoBoton", typeof(RectTransform), typeof(TextMeshProUGUI));
                textoBtnGo.transform.SetParent(btnDetenerGo.transform, false);
                var textoBtnRt = textoBtnGo.GetComponent<RectTransform>();
                textoBtnRt.anchorMin = Vector2.zero;
                textoBtnRt.anchorMax = Vector2.one;
                textoBtnRt.offsetMin = Vector2.zero;
                textoBtnRt.offsetMax = Vector2.zero;
                var textoBtnTmp = textoBtnGo.GetComponent<TextMeshProUGUI>();
                ConfigurarTMP(textoBtnTmp, "DETENER Y VOLVER A 1X", 13f, TextAlignmentOptions.Center, new Color(0.95f, 0.95f, 1f, 1f), true);

                botonDetenerMaxVel = btnDetenerGo.GetComponent<Button>();
                botonDetenerMaxVel.onClick.AddListener(CerrarModalMaxVelocidad);

                modalMaxVelocidad.SetActive(false);
            }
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
        }
    }
}
