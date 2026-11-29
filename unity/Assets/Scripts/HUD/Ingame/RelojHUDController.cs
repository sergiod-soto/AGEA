// Assets/Scripts/HUD/Ingame/RelojHUDController.cs
using System;
using Assets.Scripts.Core.Logica.Foco;
using Assets.Scripts.Core.Mundo.Datos;
using ComunicacionRemota;
using TMPro;
using UnityEngine;
using UnityEngine.UI;

namespace Assets.Scripts.HUD.Ingame
{
    /// <summary>
    /// Controlador del reloj en el HUD superior central de la pantalla.
    /// Muestra el día actual y la hora ingame en tiempo real, actualizándose
    /// con cada tick recibido de la simulación.
    /// </summary>
    public class RelojHUDController : MonoBehaviour
    {
        public static RelojHUDController Instance { get; private set; }

        [Header("Referencias UI")]
        [SerializeField] private GameObject panelReloj;
        [SerializeField] private TMP_Text textoReloj;

        private TraductorMundo _traductorMundo;
        private IFocoStream _focoStream;
        private long _ultimoTick = 0;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
        private static void AutoInicializar()
        {
            if (UnityEngine.Object.FindAnyObjectByType<RelojHUDController>() == null)
            {
                var go = new GameObject("RelojHUDController", typeof(RelojHUDController));
                UnityEngine.Object.DontDestroyOnLoad(go);
            }
        }

#if UNITY_EDITOR
        [UnityEditor.MenuItem("AGEA/Configurar Reloj HUD en Escena")]
        public static void ConfigurarEnEscenaEditor()
        {
            var controller = UnityEngine.Object.FindAnyObjectByType<RelojHUDController>();
            if (controller == null)
            {
                var go = new GameObject("RelojHUDController", typeof(RelojHUDController));
                controller = go.GetComponent<RelojHUDController>();
            }
            controller.ConstruirUIDinamicaSiEsNecesario();
            UnityEditor.EditorUtility.SetDirty(controller.gameObject);
            Debug.Log("[RelojHUDController] Reloj HUD configurado en la escena correctamente.");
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
            ConectarFuentes();
            ActualizarTextoReloj();
        }

        private void OnDestroy()
        {
            if (_traductorMundo != null)
            {
                _traductorMundo.OnDatosActualizados -= ActualizarTextoReloj;
            }

            if (_focoStream != null)
            {
                _focoStream.OnActualizacionRecibida -= ManejarActualizacionFoco;
            }
        }

        private void Update()
        {
            if (_traductorMundo == null || _focoStream == null)
            {
                ConectarFuentes();
            }
        }

        private void ConectarFuentes()
        {
            if (_traductorMundo == null)
            {
                _traductorMundo = UnityEngine.Object.FindAnyObjectByType<TraductorMundo>();
                if (_traductorMundo != null)
                {
                    _traductorMundo.OnDatosActualizados += ActualizarTextoReloj;
                }
            }

            if (_focoStream == null)
            {
                try
                {
                    if (ServiceLocator.Instance != null && ServiceLocator.Instance.TryGet<IFocoStream>(out var stream))
                    {
                        _focoStream = stream;
                        if (_focoStream != null)
                        {
                            _focoStream.OnActualizacionRecibida += ManejarActualizacionFoco;
                            _ultimoTick = (long)_focoStream.TickActual;
                            ActualizarTextoReloj();
                        }
                    }
                }
                catch (Exception)
                {
                    // ServiceLocator puede no estar listo todavía
                }
            }
        }

        private void ManejarActualizacionFoco(ActualizacionFoco actualizacion)
        {
            if (actualizacion == null || !actualizacion.Ok) return;

            _ultimoTick = (long)actualizacion.TickActual;
            ActualizarTextoReloj();
        }

        public void ActualizarTextoReloj()
        {
            if (textoReloj == null) return;

            int dia = 1;
            int hora = 0;
            int minuto = 0;
            int segundo = 0;

            if (_traductorMundo?.TiempoActual != null)
            {
                var t = _traductorMundo.TiempoActual;
                dia = t.Dia > 0 ? t.Dia : 1;
                hora = t.Hora;
                minuto = t.Minuto;
                segundo = t.Segundo;
            }
            else
            {
                long totalSeg = Math.Max(0, _ultimoTick);
                dia = (int)(totalSeg / 86400) + 1;
                long segDia = totalSeg % 86400;
                hora = (int)(segDia / 3600);
                minuto = (int)((segDia % 3600) / 60);
                segundo = (int)(segDia % 60);
            }

            textoReloj.text = $"<color=#55DDFF><b>DÍA {dia}</b></color>   <color=#445566>|</color>   <color=#FFFFFF><b>{hora:D2}:{minuto:D2}:{segundo:D2}</b></color>";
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

            if (panelReloj != null) return;

            // Panel contenedor en la parte superior central
            var panelGo = new GameObject("PanelRelojHUD", typeof(RectTransform), typeof(Image));
            panelGo.transform.SetParent(canvas.transform, false);

            var panelRt = panelGo.GetComponent<RectTransform>();
            panelRt.anchorMin = new Vector2(0.5f, 1f);
            panelRt.anchorMax = new Vector2(0.5f, 1f);
            panelRt.pivot = new Vector2(0.5f, 1f);
            panelRt.anchoredPosition = new Vector2(0f, -12f);
            panelRt.sizeDelta = new Vector2(290f, 42f);

            var panelImg = panelGo.GetComponent<Image>();
            panelImg.color = new Color(0.09f, 0.11f, 0.15f, 0.88f);

            // Borde inferior sutil de acento
            var bordeGo = new GameObject("BordeAcento", typeof(RectTransform), typeof(Image));
            bordeGo.transform.SetParent(panelGo.transform, false);
            var bordeRt = bordeGo.GetComponent<RectTransform>();
            bordeRt.anchorMin = new Vector2(0f, 0f);
            bordeRt.anchorMax = new Vector2(1f, 0f);
            bordeRt.pivot = new Vector2(0.5f, 0f);
            bordeRt.anchoredPosition = Vector2.zero;
            bordeRt.sizeDelta = new Vector2(0f, 2.5f);
            bordeGo.GetComponent<Image>().color = new Color(0.25f, 0.65f, 0.95f, 0.75f);

            // Texto Día y Hora
            var textoGo = new GameObject("TextoDiaHora", typeof(RectTransform), typeof(TextMeshProUGUI));
            textoGo.transform.SetParent(panelGo.transform, false);
            var textoRt = textoGo.GetComponent<RectTransform>();
            textoRt.anchorMin = Vector2.zero;
            textoRt.anchorMax = Vector2.one;
            textoRt.offsetMin = new Vector2(10f, 0f);
            textoRt.offsetMax = new Vector2(-10f, 0f);

            var tmp = textoGo.GetComponent<TextMeshProUGUI>();
            ConfigurarTMP(tmp, "<color=#55DDFF><b>DÍA 1</b></color>   <color=#445566>|</color>   <color=#FFFFFF><b>00:00:00</b></color>", 17f, TextAlignmentOptions.Center, Color.white, true);

            textoReloj = tmp;
            panelReloj = panelGo;
        }

        private static void ConfigurarTMP(TMP_Text tmp, string texto, float tamano, TextAlignmentOptions alineacion, Color color, bool negrita)
        {
            tmp.text = texto;
            tmp.fontSize = tamano;
            tmp.fontStyle = negrita ? FontStyles.Bold : FontStyles.Normal;
            tmp.alignment = alineacion;
            tmp.color = color;
            tmp.raycastTarget = false;
        }
    }
}
