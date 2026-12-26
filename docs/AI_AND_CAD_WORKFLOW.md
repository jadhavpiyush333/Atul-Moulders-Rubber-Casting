# AI Design Studio & Rhino 3D CAD Workflow

**Document Status:** Phase 0 Baseline  
**Principle:** Strict separation between conceptual AI visualization and genuine manufacturing-ready Rhino `.3dm` geometry.

---

## 1. AI-to-Rhino CAD End-to-End Workflow Diagram

```mermaid
flowchart TD
    subgraph CustomerAI["1. AI Design Studio (Customer App — Conceptual Only)"]
        C_INPUT["Customer Inputs:\nType, Metal, Purity, Style, Gemstones,\nApprox Size, Prompt, Optional Reference Photo"]
        CONSENT{"AI_PROCESSING_CONSENT\n& Daily Quota OK?"}
        AI_SVC["Python ai_service\n(Server API Keys, Prompt Filter, Cost Log)"]
        AI_OUT["2–4 Design Variants Saved\n(Tagged: AI CONCEPT ONLY — NOT CAD\nNo weight/tolerance/price invented)"]
        C_EDIT["Follow-up Edits / Save / Compare"]
        C_SUB["Submit Selected Concept as Custom Request"]

        C_INPUT --> CONSENT
        CONSENT -->|No| BLOCK_AI["Prompt Consent / Quota Notice"]
        CONSENT -->|Yes| AI_SVC --> AI_OUT --> C_EDIT --> C_SUB
    end

    subgraph ShopCAD["2. CAD Preparation & Rhino 3D Loop (Shop App + Designer Laptop)"]
        O_REV["Owner Reviews Request & Creates CAD Job\n(Attaches AI Concept / Refs + Measurements)"]
        CAD_SEED["cad_service Attempts Parametric .3dm\n(rhino3dm NURBS/B-rep + 7 Layers + Metadata)"]
        SEED_CHK{"Parametric .3dm\nSupported?"}
        SEED_OK["Seed .3dm Ready\n(status: SEED_READY)"]
        MANUAL["Flag: MANUAL_CAD_REQUIRED\n(No fake STL/mesh substitution!)"]
        DL["Designer Downloads Seed/Refs\n& Models in Rhino 3D on Laptop"]
        UL["New .3dm Revision Uploaded to Shop App\n(+ optional preview renders / STL/3MF exports)"]
        VAL["cad_service Validates .3dm:\nHeader, Units, Bounds, 7 Layers,\nMetadata, NURBS/SubD/Brep vs Mesh-Only"]
        MESH_CHK{"Genuine Editable\nGeometry?"}
        REJECT_MESH["Flag: MESH_ONLY_NOT_EDITABLE\n(Cannot mark as Editable CAD)"]
        O_APP["Owner Reviews Preview & Notes"]
        C_APP["Customer Approves Exact CAD Revision\n(where required)"]
        LOCK["Owner Locks Approved Revision\n(is_locked = true; future edits -> Rev + 1)"]

        O_REV --> CAD_SEED --> SEED_CHK
        SEED_CHK -->|Yes| SEED_OK --> DL
        SEED_CHK -->|No| MANUAL --> DL
        DL --> UL --> VAL --> MESH_CHK
        MESH_CHK -->|No| REJECT_MESH --> DL
        MESH_CHK -->|Yes| O_APP --> C_APP --> LOCK
    end

    C_SUB --> O_REV
```

---

## 2. AI Design Studio Boundaries & Disclosures

1. **Clear Concept Labelling:** Every AI image displays a persistent badge (`"AI Concept Only — Not a Manufacturing Specification or Final Price"`) in English/Hindi.
2. **Prohibited AI Hallucinations:** The AI service never generates or persists binding metal weights, exact stone carat weights, wall-thickness tolerances, structural strength guarantees, or rupee prices.
3. **Prohibited AI Authority:** `ai_service` has zero database permissions to read or modify metal rates, ledgers, payments, inventory, or official order confirmations.
4. **Privacy & Model Training:** Before first AI generation, the Customer App collects explicit `AI_PROCESSING_CONSENT` disclosing the third-party AI processor. Customer reference images are validated (MIME magic bytes + max 10 MB + EXIF strip) and never sent to training endpoints where provider opt-out is configured.

---

## 3. Native Editable Rhino `.3dm` Specification

### 3.1 Mandatory 7-Layer Structure
Every generated or designer-uploaded `.3dm` file validated by `services/cad_service` must organize geometry under:

1. `01_METAL_BODY` — Shanks, bezels, heads, chassis (MUST contain NURBS/B-rep/SubD/Extrusion)
2. `02_GEMSTONES` — Gem seat placeholders / reference stone solids
3. `03_STONE_SETTINGS` — Prongs, pavé beads, channels, collets (editable B-rep/NURBS)
4. `04_DECORATION` — Filigree, milgrain, gallery motifs
5. `05_ENGRAVING` — Inner-band text / hallmark placement curves
6. `06_DIMENSIONS` — Callout dimensions, ring inner-diameter reference
7. `07_REFERENCE` — Background sketch planes, reference meshes (mesh allowed **only** on reference layer)

### 3.2 Embedded Rhino Document UserText Metadata
Stored via `File3dm.Strings` (`SetUserString`) inside the `.3dm` archive:
- `design_id`
- `cad_job_id`
- `order_id` (or `order_request_id`)
- `revision`
- `units` (`Millimeters`)
- `dimensions_mm` (bounding box `X x Y x Z`)
- `ring_size` (or bangle/bracelet spec)
- `materials` (e.g., `22K Yellow Gold + Customer Natural Ruby`)
- `design_instructions`

### 3.3 Automated `.3dm` Validation Checks (`services/cad_service` via `rhino3dm`)

| Check | Pass Criteria | Failure Handling |
|---|---|---|
| File Integrity | Opens cleanly with `rhino3dm.File3dm.Read`, non-empty model | `VALIDATION_FAILED` |
| Units | Document model unit system = `Millimeters` | Warning / Failed if undefined/meters |
| Layer Structure | Presence of canonical layers (`01_METAL_BODY` .. `07_REFERENCE`) | `VALIDATION_FAILED` (lists missing layers) |
| Editable Geometry Gate | Objects on `01_METAL_BODY` (and `03_STONE_SETTINGS` if present) are `Brep`, `NurbsSurface`, `SubD`, or `Extrusion` | **`MESH_ONLY_NOT_EDITABLE`** — explicitly blocked from being labelled editable CAD |
| Missing Geometry | `01_METAL_BODY` has >= 1 valid object; bounding box within plausible jewellery bounds (e.g., 2 mm – 300 mm) | `VALIDATION_FAILED` |
| Clearance & Thickness Heuristics | Bounding-box proximity/clearance check between `02_GEMSTONES` and `01_METAL_BODY`/`03_STONE_SETTINGS` + wall-thickness advisories where inspectable | Advisory flags surfaced to Owner + Designer checklist |
| Secondary Formats | `.stl` / `.3mf` allowed strictly as supplementary `secondary_exports`, **never** accepted in place of `.3dm` | — |

> [!NOTE]
> `rhino3dm` (openNURBS) provides full `.3dm` reading/writing, layer/UserText inspection, bounding boxes, and NURBS/Brep/SubD/Mesh object classification without needing a Windows Rhino license on the backend server. Deep B-rep boolean interference / wall-thickness raycasting requires RhinoCommon / Rhino.Compute if added later; `cad_service` will honestly report heuristic vs full B-rep checks and enforce human designer sign-off.
