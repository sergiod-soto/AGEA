// Assets/Scripts/HUD/Ingame/NubesOverlayController.cs
using System;
using Assets.Scripts.Core.Logica.Foco;
using Assets.Scripts.Core.Mundo.Datos;
using UnityEngine;
using UnityEngine.UI;

namespace Assets.Scripts.HUD.Ingame
{
    /// <summary>
    /// Controlador del overlay atmosférico de nubes en la parte superior de la pantalla (~10%).
    /// - La celda de referencia es la celda del mundo situada en el centro de la pantalla.
    /// - Si dicha celda tiene nubes, se muestra el overlay semitransparente con textura procedural de nubes.
    /// - El tono y luminosidad se adaptan al % de luz (sol / radiación): brillante a 100% de luz,
    ///   oscurecido en días encapotados / baja luz.
    /// - Por la noche adquiere un tono azulado ambiental suave (simulación nocturna).
    /// </summary>
    public class NubesOverlayController : MonoBehaviour
    {
        public static NubesOverlayController Instance { get; private set; }

        [Header("Configuración Geométrica")]
        [Tooltip("Porcentaje de la pantalla que cubre el overlay en la parte superior (0.10 = 10%).")]
        [Range(0.05f, 0.30f)]
        [SerializeField] private float alturaPorcentaje = 0.10f;

        [Header("Velocidad de Transiciones")]
        [SerializeField] private float velocidadTransicionAlpha = 1.8f;
        [SerializeField] private float velocidadCambioColor = 2.5f;
        [SerializeField] private float escalaViento = 0.003f;

        [Header("Colores de Iluminación")]
        [Tooltip("Color de nubes a pleno día soleado (100% de luz).")]
        [SerializeField] private Color colorDiaSoleado = new Color(0.96f, 0.96f, 0.98f, 1.0f);

        [Tooltip("Color de nubes en días oscuros / tormentosos / baja luz diurna.")]
        [SerializeField] private Color colorDiaOscuro = new Color(0.24f, 0.26f, 0.30f, 1.0f);

        [Tooltip("Color de nubes por la noche: azulado suave para simular la luz nocturna.")]
        [SerializeField] private Color colorNoche = new Color(0.18f, 0.25f, 0.40f, 1.0f);

        [Header("Referencias UI Internas")]
        [SerializeField] private GameObject panelRaiz;
        [SerializeField] private CanvasGroup canvasGroup;
        [SerializeField] private RawImage rawImageCapa1;
        [SerializeField] private RawImage rawImageCapa2;

        private Camera _camara;
        private TraductorMundo _traductorMundo;
        private Texture2D _texturaNubes1;
        private Texture2D _texturaNubes2;

        private float _alphaActual = 0f;
        private Color _colorActual = new Color(0.96f, 0.96f, 0.98f, 1.0f);
        private float _scrollUv1 = 0f;
        private float _scrollUv2 = 0f;

        // Estado público observable para depuración o tests
        public bool HayNubesActuales { get; private set; }
        public float PorcentajeLuzActual { get; private set; }
        public float FactorNocheActual { get; private set; }
        public float DensidadNubeActual { get; private set; }
        public Vector2Int CeldaCentroActual { get; private set; }
        public Color ColorActual => _colorActual;
        public float AlphaActual => _alphaActual;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
        private static void AutoInicializar()
        {
            if (UnityEngine.Object.FindAnyObjectByType<NubesOverlayController>() == null)
            {
                var go = new GameObject("NubesOverlayController", typeof(NubesOverlayController));
                UnityEngine.Object.DontDestroyOnLoad(go);
            }
        }

#if UNITY_EDITOR
        [UnityEditor.MenuItem("AGEA/Configurar Overlay de Nubes en Escena")]
        public static void ConfigurarEnEscenaEditor()
        {
            var controller = UnityEngine.Object.FindAnyObjectByType<NubesOverlayController>();
            if (controller == null)
            {
                var go = new GameObject("NubesOverlayController", typeof(NubesOverlayController));
                controller = go.GetComponent<NubesOverlayController>();
            }
            controller.ConstruirUIDinamicaSiEsNecesario();
            UnityEditor.EditorUtility.SetDirty(controller.gameObject);
            Debug.Log("[NubesOverlayController] Overlay de nubes configurado en la escena correctamente.");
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

            _colorActual = colorDiaSoleado;
            GenerarTexturasProcedurales();
            ConstruirUIDinamicaSiEsNecesario();
        }

        private void Start()
        {
            ConectarReferencias();
            ActualizarEstadoInmediato();
        }

        private void OnDestroy()
        {
            if (_traductorMundo != null)
            {
                _traductorMundo.OnDatosActualizados -= ActualizarEstadoInmediato;
            }

            if (_texturaNubes1 != null)
            {
                Destroy(_texturaNubes1);
                _texturaNubes1 = null;
            }

            if (_texturaNubes2 != null)
            {
                Destroy(_texturaNubes2);
                _texturaNubes2 = null;
            }
        }

        private void Update()
        {
            if (_camara == null || _traductorMundo == null)
            {
                ConectarReferencias();
            }

            // 1. Obtener celda del centro de la pantalla
            if (TryObtenerCeldaCentroPantalla(out int cx, out int cy))
            {
                CeldaCentroActual = new Vector2Int(cx, cy);
            }

            // 2. Consultar atmósfera y tiempo
            DatosAtmosfera atm = _traductorMundo?.ObtenerAtmosfera(CeldaCentroActual.x, CeldaCentroActual.y);
            DatosTiempo tiempo = _traductorMundo?.TiempoActual;

            // 3. Evaluar presencia y densidad de nubes
            bool hayNubes = false;
            float densidad = 0f;

            if (atm != null)
            {
                if (atm.Lluvia > 0f || atm.PorcentajeLluvia >= 50f)
                {
                    hayNubes = true;
                    float factorLluvia = Mathf.Clamp01(atm.Lluvia / 0.002f);
                    densidad = Mathf.Lerp(0.85f, 1.0f, factorLluvia);
                }
                else if (atm.Nube > 1e-6f)
                {
                    hayNubes = true;
                    densidad = Mathf.Clamp01(atm.Nube / 1.0e-4f);
                }
                else if (atm.PorcentajeLluvia > 0.5f)
                {
                    hayNubes = true;
                    densidad = Mathf.Clamp01(atm.PorcentajeLluvia / 50f);
                }
            }

            HayNubesActuales = hayNubes;
            DensidadNubeActual = densidad;

            // Transparencia objetivo de las nubes (overlay con transparencia)
            float targetAlpha = hayNubes ? Mathf.Lerp(0.40f, 0.90f, densidad) : 0f;

            // 4. Evaluar % de luz
            float porcentajeLuz = 100f;
            if (atm != null)
            {
                if (atm.PorcentajeSol > 0f)
                {
                    porcentajeLuz = atm.PorcentajeSol;
                }
                else if (atm.Radiacion > 0f)
                {
                    porcentajeLuz = Mathf.Clamp((atm.Radiacion / 1000f) * 100f, 0f, 100f);
                }
                else
                {
                    porcentajeLuz = 0f;
                }
            }
            PorcentajeLuzActual = porcentajeLuz;

            // 5. Evaluar factor noche
            float factorNoche = 0f;
            if (tiempo != null)
            {
                float horaDecimal = tiempo.Hora + (tiempo.Minuto / 60f) + (tiempo.Segundo / 3600f);
                if (horaDecimal >= 21f || horaDecimal < 5f)
                {
                    factorNoche = 1f;
                }
                else if (horaDecimal >= 19.5f && horaDecimal < 21f)
                {
                    // Atardecer progresivo a noche
                    factorNoche = (horaDecimal - 19.5f) / 1.5f;
                }
                else if (horaDecimal >= 5f && horaDecimal < 6.5f)
                {
                    // Amanecer progresivo de noche a día
                    factorNoche = 1f - ((horaDecimal - 5f) / 1.5f);
                }
                else
                {
                    factorNoche = 0f;
                }
            }
            else
            {
                // Si aún no hay reloj disponible, inferir noche si la radiación solar es cero
                factorNoche = (porcentajeLuz <= 0.01f) ? 1f : 0f;
            }
            FactorNocheActual = factorNoche;

            // 6. Calcular color objetivo:
            //    - De día: interpolación entre oscuro y soleado según % de luz
            //    - De noche: azulado suave ambiental
            float factorLuz = Mathf.Clamp01(porcentajeLuz / 100f);
            Color colorDiurno = Color.Lerp(colorDiaOscuro, colorDiaSoleado, factorLuz);
            Color colorTarget = Color.Lerp(colorDiurno, colorNoche, factorNoche);

            // 7. Interpolaciones suaves
            _colorActual = Color.Lerp(_colorActual, colorTarget, Time.deltaTime * velocidadCambioColor);
            _alphaActual = Mathf.MoveTowards(_alphaActual, targetAlpha, Time.deltaTime * velocidadTransicionAlpha);

            // 8. Aplicar al panel y capas visuales
            if (panelRaiz != null)
            {
                bool debeEstarActivo = _alphaActual > 0.001f || targetAlpha > 0.001f;
                if (panelRaiz.activeSelf != debeEstarActivo)
                {
                    panelRaiz.SetActive(debeEstarActivo);
                }
            }

            if (canvasGroup != null)
            {
                canvasGroup.alpha = _alphaActual;
            }

            // 9. Animación orgánica de desplazamiento por viento
            float vientoX = 0f;
            if (atm?.Viento?.Direccion != null)
            {
                vientoX = atm.Viento.Intensidad * atm.Viento.Direccion.X;
            }

            float vel1 = 0.008f + (vientoX * escalaViento);
            float vel2 = 0.015f + (vientoX * escalaViento * 1.5f);

            _scrollUv1 = (_scrollUv1 + (vel1 * Time.deltaTime)) % 1f;
            _scrollUv2 = (_scrollUv2 + (vel2 * Time.deltaTime)) % 1f;

            if (rawImageCapa1 != null)
            {
                rawImageCapa1.uvRect = new Rect(_scrollUv1, 0f, 2f, 1f);
                rawImageCapa1.color = _colorActual;
            }

            if (rawImageCapa2 != null)
            {
                rawImageCapa2.uvRect = new Rect(_scrollUv2, 0f, 3f, 1f);
                rawImageCapa2.color = new Color(_colorActual.r, _colorActual.g, _colorActual.b, 0.70f);
            }
        }

        private void ConectarReferencias()
        {
            if (_camara == null)
            {
                _camara = Camera.main;
                if (_camara == null)
                {
                    _camara = UnityEngine.Object.FindAnyObjectByType<Camera>();
                }
            }

            if (_traductorMundo == null)
            {
                _traductorMundo = UnityEngine.Object.FindAnyObjectByType<TraductorMundo>();
                if (_traductorMundo != null)
                {
                    _traductorMundo.OnDatosActualizados += ActualizarEstadoInmediato;
                }
            }
        }

        private void ActualizarEstadoInmediato()
        {
            if (!TryObtenerCeldaCentroPantalla(out int cx, out int cy)) return;
            CeldaCentroActual = new Vector2Int(cx, cy);

            var atm = _traductorMundo?.ObtenerAtmosfera(cx, cy);
            if (atm == null) return;

            bool hayNubes = (atm.Nube > 1e-6f || atm.Lluvia > 0f || atm.PorcentajeLluvia > 0.5f);
            HayNubesActuales = hayNubes;

            float luz = atm.PorcentajeSol > 0f ? atm.PorcentajeSol : Mathf.Clamp((atm.Radiacion / 1000f) * 100f, 0f, 100f);
            PorcentajeLuzActual = luz;
        }

        /// <summary>
        /// Obtiene la celda del mundo situada exactamente en el centro de la pantalla.
        /// </summary>
        public bool TryObtenerCeldaCentroPantalla(out int celdaX, out int celdaY)
        {
            celdaX = 0;
            celdaY = 0;

            if (_camara == null)
            {
                _camara = Camera.main ?? UnityEngine.Object.FindAnyObjectByType<Camera>();
                if (_camara == null) return false;
            }

            // Centro de la pantalla en coordenadas de Viewport (0.5, 0.5)
            Vector3 worldPos = _camara.ViewportToWorldPoint(new Vector3(0.5f, 0.5f, -_camara.transform.position.z));

            if (_traductorMundo == null)
            {
                _traductorMundo = UnityEngine.Object.FindAnyObjectByType<TraductorMundo>();
            }

            if (_traductorMundo != null && _traductorMundo.Tilemap != null)
            {
                Vector3Int celdaTilemap = _traductorMundo.Tilemap.WorldToCell(worldPos);
                celdaX = celdaTilemap.x;
                celdaY = celdaTilemap.y;
            }
            else
            {
                celdaX = Mathf.FloorToInt(worldPos.x);
                celdaY = Mathf.FloorToInt(worldPos.y);
            }

            return true;
        }

        private void GenerarTexturasProcedurales()
        {
            if (_texturaNubes1 == null)
            {
                _texturaNubes1 = GenerarTexturaNubes(512, 128, 3.5f, 1.8f, 10.5f);
            }
            if (_texturaNubes2 == null)
            {
                _texturaNubes2 = GenerarTexturaNubes(512, 128, 5.0f, 2.4f, 42.8f);
            }

            if (rawImageCapa1 != null && rawImageCapa1.texture == null)
            {
                rawImageCapa1.texture = _texturaNubes1;
            }
            if (rawImageCapa2 != null && rawImageCapa2.texture == null)
            {
                rawImageCapa2.texture = _texturaNubes2;
            }
        }

        /// <summary>
        /// Genera una textura procedural de nubes con repetición horizontal suave (seamless)
        /// y un desvanecimiento vertical hacia abajo para que el límite inferior del 10%
        /// se difumine orgánicamente sin bordes cortados.
        /// </summary>
        private static Texture2D GenerarTexturaNubes(int ancho, int alto, float escalaX, float escalaY, float semilla)
        {
            var tex = new Texture2D(ancho, alto, TextureFormat.RGBA32, false);
            tex.name = $"TexturaProceduralNubes_{semilla:F1}";
            tex.wrapModeU = TextureWrapMode.Repeat;
            tex.wrapModeV = TextureWrapMode.Clamp;
            tex.filterMode = FilterMode.Bilinear;

            Color[] pixeles = new Color[ancho * alto];

            for (int y = 0; y < alto; y++)
            {
                float v = (float)y / (alto - 1);
                // En v=1 (parte superior de la pantalla) la nube es más compacta;
                // hacia v=0 (borde inferior del 10%) se desvanece suavemente a 0
                float fadeVertical = Mathf.Pow(Mathf.Clamp01(v), 0.70f);
                float desvanecimientoInferior = Mathf.SmoothStep(0f, 0.40f, v);
                float mascaraVertical = fadeVertical * desvanecimientoInferior;

                for (int x = 0; x < ancho; x++)
                {
                    float u = (float)x / ancho;

                    // Muestreo con repetición horizontal perfecta en los extremos
                    float x1 = (u * escalaX) + semilla;
                    float x2 = ((u - 1f) * escalaX) + semilla;
                    float yCoord1 = (v * escalaY) + (semilla * 0.5f);

                    // Octava 1: Masas principales de nubes
                    float n1_a = Mathf.PerlinNoise(x1, yCoord1);
                    float n1_b = Mathf.PerlinNoise(x2, yCoord1);
                    float o1 = Mathf.Lerp(n1_a, n1_b, u);

                    // Octava 2: Detalles y esponjosidad media
                    float x2_1 = (u * escalaX * 2.2f) + semilla + 17.3f;
                    float x2_2 = ((u - 1f) * escalaX * 2.2f) + semilla + 17.3f;
                    float yCoord2 = (v * escalaY * 2.2f) + (semilla * 0.5f) + 11.1f;
                    float n2_a = Mathf.PerlinNoise(x2_1, yCoord2);
                    float n2_b = Mathf.PerlinNoise(x2_2, yCoord2);
                    float o2 = Mathf.Lerp(n2_a, n2_b, u);

                    // Octava 3: Volutas finas
                    float x3_1 = (u * escalaX * 4.8f) + semilla + 31.7f;
                    float x3_2 = ((u - 1f) * escalaX * 4.8f) + semilla + 31.7f;
                    float yCoord3 = (v * escalaY * 4.8f) + (semilla * 0.5f) + 23.9f;
                    float n3_a = Mathf.PerlinNoise(x3_1, yCoord3);
                    float n3_b = Mathf.PerlinNoise(x3_2, yCoord3);
                    float o3 = Mathf.Lerp(n3_a, n3_b, u);

                    // FBM (Fractal Brownian Motion)
                    float fbm = (o1 * 0.55f) + (o2 * 0.30f) + (o3 * 0.15f);

                    // Umbral suave de nube
                    float formaNube = Mathf.Clamp01((fbm - 0.28f) / 0.52f);
                    float alpha = formaNube * mascaraVertical;

                    float luminosidad = Mathf.Lerp(0.88f, 1.0f, formaNube);
                    pixeles[(y * ancho) + x] = new Color(luminosidad, luminosidad, luminosidad, alpha);
                }
            }

            tex.SetPixels(pixeles);
            tex.Apply();
            return tex;
        }

        private void ConstruirUIDinamicaSiEsNecesario()
        {
            if (panelRaiz != null) return;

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

            // Panel contenedor anclado al 10% superior de la pantalla
            var panelGo = new GameObject("PanelNubesOverlay", typeof(RectTransform), typeof(CanvasGroup));
            panelGo.transform.SetParent(canvas.transform, false);
            panelGo.transform.SetAsFirstSibling(); // Detrás del reloj y menús del HUD

            var panelRt = panelGo.GetComponent<RectTransform>();
            panelRt.anchorMin = new Vector2(0f, 1f - alturaPorcentaje); // Por defecto 0.90f (10% superior)
            panelRt.anchorMax = new Vector2(1f, 1f);
            panelRt.pivot = new Vector2(0.5f, 1f);
            panelRt.offsetMin = Vector2.zero;
            panelRt.offsetMax = Vector2.zero;

            canvasGroup = panelGo.GetComponent<CanvasGroup>();
            canvasGroup.alpha = 0f;
            canvasGroup.blocksRaycasts = false;
            canvasGroup.interactable = false;

            // Capa 1: Nubes base principales
            var capa1Go = new GameObject("CapaNubesPrincipal", typeof(RectTransform), typeof(RawImage));
            capa1Go.transform.SetParent(panelGo.transform, false);
            var capa1Rt = capa1Go.GetComponent<RectTransform>();
            capa1Rt.anchorMin = Vector2.zero;
            capa1Rt.anchorMax = Vector2.one;
            capa1Rt.offsetMin = Vector2.zero;
            capa1Rt.offsetMax = Vector2.zero;

            rawImageCapa1 = capa1Go.GetComponent<RawImage>();
            rawImageCapa1.texture = _texturaNubes1;
            rawImageCapa1.raycastTarget = false;

            // Capa 2: Volutas y detalle de nubes
            var capa2Go = new GameObject("CapaNubesDetalle", typeof(RectTransform), typeof(RawImage));
            capa2Go.transform.SetParent(panelGo.transform, false);
            var capa2Rt = capa2Go.GetComponent<RectTransform>();
            capa2Rt.anchorMin = Vector2.zero;
            capa2Rt.anchorMax = Vector2.one;
            capa2Rt.offsetMin = Vector2.zero;
            capa2Rt.offsetMax = Vector2.zero;

            rawImageCapa2 = capa2Go.GetComponent<RawImage>();
            rawImageCapa2.texture = _texturaNubes2;
            rawImageCapa2.raycastTarget = false;

            panelRaiz = panelGo;
        }
    }
}
