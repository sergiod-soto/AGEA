using UnityEngine;
using UnityEngine.EventSystems;
#if ENABLE_INPUT_SYSTEM
using UnityEngine.InputSystem;
#endif
using Assets.Scripts.Core.Logica.Foco;
using Assets.Scripts.HUD.Ingame;

public class ClicManager : MonoBehaviour
{
    [Header("Referencias")]
    [SerializeField] private Camera camara;
    [SerializeField] private TraductorMundo traductorMundo;

    private void Awake()
    {
        InicializarReferencias();
    }

    private void InicializarReferencias()
    {
        if (camara == null)
        {
            camara = Camera.main;
        }
        if (traductorMundo == null)
        {
            traductorMundo = UnityEngine.Object.FindAnyObjectByType<TraductorMundo>();
        }
    }

    void Update()
    {
        bool click = false;
#if ENABLE_INPUT_SYSTEM
        if (Mouse.current != null && Mouse.current.leftButton.wasPressedThisFrame)
            click = true;
#endif
#if ENABLE_LEGACY_INPUT_MANAGER
        if (Input.GetMouseButtonDown(0))
            click = true;
#endif

        if (click)
        {
            // Ignorar clic si el cursor está sobre cualquier elemento de interfaz gráfica (UI)
            if (EventSystem.current != null && EventSystem.current.IsPointerOverGameObject())
            {
                return;
            }

            if (camara == null)
            {
                InicializarReferencias();
                if (camara == null) return;
            }

            Vector2 screenPos = Vector2.zero;
#if ENABLE_INPUT_SYSTEM
            if (Mouse.current != null)
                screenPos = Mouse.current.position.ReadValue();
#endif
#if ENABLE_LEGACY_INPUT_MANAGER
            screenPos = Input.mousePosition;
#endif

            // Coordenadas de mundo
            Vector3 worldPos = camara.ScreenToWorldPoint(new Vector3(screenPos.x, screenPos.y, -camara.transform.position.z));

            if (traductorMundo == null)
            {
                InicializarReferencias();
            }

            int celdaX, celdaY;
            if (traductorMundo != null && traductorMundo.Tilemap != null)
            {
                Vector3Int celdaTilemap = traductorMundo.Tilemap.WorldToCell(worldPos);
                celdaX = celdaTilemap.x;
                celdaY = celdaTilemap.y;
            }
            else
            {
                celdaX = Mathf.FloorToInt(worldPos.x);
                celdaY = Mathf.FloorToInt(worldPos.y);
            }

            // Notificar al overlay lateral derecho para desplegar los detalles de la celda
            var overlay = CeldaInfoOverlayController.Instance ?? UnityEngine.Object.FindAnyObjectByType<CeldaInfoOverlayController>();
            if (overlay != null)
            {
                overlay.MostrarCelda(celdaX, celdaY);
            }
            else
            {
                Debug.Log($"[ClicManager] Clic en celda ({celdaX}, {celdaY}) - Overlay no encontrado.");
            }
        }
    }
}
