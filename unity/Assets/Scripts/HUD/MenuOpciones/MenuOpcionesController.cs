// Assets/Scripts/HUD/MenuOpciones/MenuOpcionesController.cs
using System;
using UnityEngine;
using UnityEngine.UI;
using TMPro;
#if ENABLE_INPUT_SYSTEM
using UnityEngine.InputSystem;
#endif
using ComunicacionRemota;

namespace Assets.Scripts.HUD.MenuOpciones
{
    /// <summary>
    /// Controlador del menú de opciones dentro del juego.
    /// 
    /// Dispone de un botón cuadrado con icono de engranaje en la esquina
    /// superior izquierda de la pantalla. Al pulsarlo se abre un panel
    /// con información (actualmente el número de tick actual).
    /// El menú se cierra volviendo a pulsar el botón o presionando Escape.
    /// </summary>
    public class MenuOpcionesController : MonoBehaviour
    {
        [Header("Referencias UI")]
        [SerializeField] private Button botonEngranaje;
        [SerializeField] private GameObject panelMenu;
        [SerializeField] private TMP_Text textoTick;
        [SerializeField] private Button botonCerrar;

        [Header("Icono")]
        [SerializeField] private Sprite spriteEngranaje;

        public bool IsMenuAbierto => panelMenu != null && panelMenu.activeSelf;

        private IFocoStream _focoStream;
        private long _ultimoTick = 0;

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
            ConstruirUIDinamicaSiEsNecesario();
        }

        private void Start()
        {
            ConectarFocoStream();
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

            // Detección de la tecla Escape para cerrar el menú si está abierto
            if (IsMenuAbierto)
            {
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
                    CerrarMenu();
                }
            }
        }

        /// <summary>
        /// Abre el menú si está cerrado o lo cierra si está abierto.
        /// </summary>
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
            }
        }

        public void CerrarMenu()
        {
            if (panelMenu != null)
            {
                panelMenu.SetActive(false);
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
        }

        private void ActualizarTextoTick()
        {
            if (textoTick != null)
            {
                textoTick.text = $"Tick actual: {_ultimoTick}";
            }
        }

        /// <summary>
        /// Genera la interfaz de usuario en el Canvas si no se configuraron referencias en el Inspector.
        /// </summary>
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

            // Asegurar EventSystem para interacción con ratón
            if (UnityEngine.Object.FindAnyObjectByType<UnityEngine.EventSystems.EventSystem>() == null)
            {
                var esGo = new GameObject("EventSystem", typeof(UnityEngine.EventSystems.EventSystem));
#if ENABLE_INPUT_SYSTEM
                esGo.AddComponent<UnityEngine.InputSystem.UI.InputSystemUIInputModule>();
#elif ENABLE_LEGACY_INPUT_MANAGER
                esGo.AddComponent<UnityEngine.EventSystems.StandaloneInputModule>();
#endif
            }

            // 1. Botón cuadrado con engranaje arriba a la izquierda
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

                // Icono del engranaje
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
                panelRt.sizeDelta = new Vector2(400f, 260f);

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
                ConfigurarTMP(tituloTmp, "OPCIONES", 20, TextAlignmentOptions.MidlineLeft, Color.white, true);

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
                ConfigurarTMP(xTmp, "✕", 16, TextAlignmentOptions.Center, Color.white, true);

                botonCerrar = btnCerrarGo.GetComponent<Button>();
                botonCerrar.onClick.AddListener(CerrarMenu);

                // Caja del tick actual
                var cajaTickGo = new GameObject("CajaTick", typeof(RectTransform), typeof(Image));
                cajaTickGo.transform.SetParent(panelGo.transform, false);
                var cajaTickRt = cajaTickGo.GetComponent<RectTransform>();
                cajaTickRt.anchorMin = new Vector2(0.08f, 0.40f);
                cajaTickRt.anchorMax = new Vector2(0.92f, 0.75f);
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
                ConfigurarTMP(textoTick, $"Tick actual: {_ultimoTick}", 22, TextAlignmentOptions.Center, new Color(0.40f, 0.85f, 1f, 1f), true);

                // Texto de ayuda
                var ayudaGo = new GameObject("TextoAyuda", typeof(RectTransform), typeof(TextMeshProUGUI));
                ayudaGo.transform.SetParent(panelGo.transform, false);
                var ayudaRt = ayudaGo.GetComponent<RectTransform>();
                ayudaRt.anchorMin = new Vector2(0.05f, 0.08f);
                ayudaRt.anchorMax = new Vector2(0.95f, 0.30f);
                ayudaRt.offsetMin = Vector2.zero;
                ayudaRt.offsetMax = Vector2.zero;
                var ayudaTmp = ayudaGo.GetComponent<TextMeshProUGUI>();
                ConfigurarTMP(ayudaTmp, "Presiona Escape o el botón para cerrar", 14, TextAlignmentOptions.Center, new Color(0.65f, 0.65f, 0.70f, 0.85f), false);

                panelMenu.SetActive(false);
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
