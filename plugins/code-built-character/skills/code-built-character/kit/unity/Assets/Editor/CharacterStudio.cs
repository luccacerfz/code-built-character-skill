// Unity (URP) studio stills of a built character, framed like a figurine product plate.
// Run through ../unity.sh <character>. Imports out/<character>, builds the scene from nothing, renders into review/unity.
// Tuned on a 1.5 m figure: sizes in metres (AO radius, soft-shadow discs) are scaled by height / 1.5.
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

public static class CharacterStudio
{
    const string Dir = "Assets/Study";
    static readonly List<string> report = new List<string>();
    static string Root => Path.GetFullPath(Path.Combine(Application.dataPath, "../.."));

    static void Note(string text) { report.Add(text); Debug.Log("[study] " + text); }

    // The build's manifest says which maps each surface really has: the texture folder can hold leftovers.
    [Serializable] class Surface { public string name, emissive; public float emissive_strength; }
    [Serializable] class Manifest { public Surface[] materials; public string character; public float height_m; }
    static Manifest manifest;
    static float scale = 1f;                                   // figure height / 1.5 m

    static string Arg(string name, string fallback)
    {
        var a = Environment.GetCommandLineArgs();
        var i = Array.IndexOf(a, name);
        return i >= 0 && i + 1 < a.Length ? a[i + 1] : fallback;
    }

    public static void Run()
    {
        var ok = true;
        try
        {
            PlayerSettings.colorSpace = ColorSpace.Linear;
            ShaderUtil.allowAsyncCompilation = false;            // never photograph a placeholder shader
            Directory.CreateDirectory(Application.dataPath + "/Study/textures");
            var source = Root + "/out/" + Arg("-character", "witchdoctor");
            manifest = JsonUtility.FromJson<Manifest>(File.ReadAllText(Directory.GetFiles(source, "*.json").First()));
            scale = manifest.height_m > 0 ? manifest.height_m / 1.5f : 1f;
            Pipeline();
            var model = Import(source, out var idle);
            Shoot(model, idle);
        }
        catch (Exception e) { ok = false; Note("FAIL " + e); }
        report.Add(ok ? "DONE" : "FAILED");
        File.WriteAllLines(Root + "/unity/report.txt", report);
        EditorApplication.Exit(ok ? 0 : 1);
    }

    // ------------------------------------------------------------------ render pipeline
    static void Pipeline()
    {
        const string rendererPath = Dir + "/StudyRenderer.asset", assetPath = Dir + "/StudyURP.asset";
        AssetDatabase.DeleteAsset(rendererPath);
        AssetDatabase.DeleteAsset(assetPath);
        var data = ScriptableObject.CreateInstance<UniversalRendererData>();
        data.postProcessData = AssetDatabase.LoadAssetAtPath<PostProcessData>("Packages/com.unity.render-pipelines.universal/Runtime/Data/PostProcessData.asset");
        data.renderingMode = RenderingMode.Forward;
        AssetDatabase.CreateAsset(data, rendererPath);
        AddOcclusion(data);
        var urp = UniversalRenderPipelineAsset.Create(data);
        AssetDatabase.CreateAsset(urp, assetPath);
        urp.msaaSampleCount = 8;
        urp.supportsHDR = true;
        urp.shadowDistance = 12;
        urp.shadowCascadeCount = 2;
        var so = new SerializedObject(urp);
        Set(so, "m_MainLightShadowmapResolution", 4096);
        Set(so, "m_SoftShadowsSupported", true);
        Set(so, "m_SoftShadowQuality", 3);
        Set(so, "m_AdditionalLightsRenderingMode", 1);
        so.ApplyModifiedPropertiesWithoutUndo();
        GraphicsSettings.defaultRenderPipeline = urp;
        QualitySettings.renderPipeline = urp;
        AssetDatabase.SaveAssets();
        Note("URP asset ready");
    }

    static void Set(SerializedObject so, string name, object value)
    {
        var p = so.FindProperty(name);
        if (p == null) { Note("setting not found: " + name); return; }
        if (value is bool b) p.boolValue = b;
        else if (value is int i) p.intValue = i;
        else if (value is float f) p.floatValue = f;
    }

    /// Screen-space occlusion is an internal feature class: made by reflection, and the stills go on without it.
    static void AddOcclusion(UniversalRendererData data)
    {
        try
        {
            var type = typeof(UniversalRenderPipelineAsset).Assembly.GetType("UnityEngine.Rendering.Universal.ScreenSpaceAmbientOcclusion");
            var feature = (ScriptableRendererFeature)ScriptableObject.CreateInstance(type);
            feature.name = "Occlusion";
            AssetDatabase.AddObjectToAsset(feature, data);
            AssetDatabase.TryGetGUIDAndLocalFileIdentifier(feature, out _, out long localId);
            var so = new SerializedObject(data);
            var list = so.FindProperty("m_RendererFeatures");
            var map = so.FindProperty("m_RendererFeatureMap");
            list.arraySize = 1;
            list.GetArrayElementAtIndex(0).objectReferenceValue = feature;
            map.arraySize = 1;
            map.GetArrayElementAtIndex(0).longValue = localId;
            so.ApplyModifiedPropertiesWithoutUndo();
            var fo = new SerializedObject(feature);
            Set(fo, "m_Settings.Intensity", 1.6f);
            Set(fo, "m_Settings.Radius", 0.11f * scale);
            Set(fo, "m_Settings.DirectLightingStrength", 0.25f);
            fo.ApplyModifiedPropertiesWithoutUndo();
            feature.Create();
            Note("screen-space occlusion added");
        }
        catch (Exception e) { Note("no screen-space occlusion: " + e.Message); }
    }

    // ------------------------------------------------------------------ the figure
    static string fbxName;

    static GameObject Import(string source, out AnimationClip idle)
    {
        var full = Application.dataPath + "/Study";
        fbxName = Path.GetFileName(Directory.GetFiles(source, "*.fbx").First());
        File.Copy(source + "/" + fbxName, full + "/" + fbxName, true);
        foreach (var f in Directory.GetFiles(source + "/textures", "*.png"))
            File.Copy(f, full + "/textures/" + Path.GetFileName(f), true);
        AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);

        foreach (var f in Directory.GetFiles(full + "/textures", "*.png"))
        {
            var ti = (TextureImporter)AssetImporter.GetAtPath(Dir + "/textures/" + Path.GetFileName(f));
            var ids = f.EndsWith("_region.png");
            ti.sRGBTexture = !ids;
            ti.filterMode = ids ? FilterMode.Point : FilterMode.Trilinear;
            ti.mipmapEnabled = !ids;
            ti.anisoLevel = 8;
            ti.maxTextureSize = 4096;
            ti.textureCompression = TextureImporterCompression.Uncompressed;
            ti.SaveAndReimport();
        }

        var path = Dir + "/" + fbxName;
        var mi = (ModelImporter)AssetImporter.GetAtPath(path);
        mi.animationType = ModelImporterAnimationType.Generic;
        mi.importBlendShapes = false;
        mi.bakeAxisConversion = true;
        mi.materialImportMode = ModelImporterMaterialImportMode.None;
        mi.isReadable = true;
        mi.animationCompression = ModelImporterAnimationCompression.Off;
        mi.SaveAndReimport();
        var clips = AssetDatabase.LoadAllAssetsAtPath(path).OfType<AnimationClip>().Where(c => !c.name.StartsWith("__preview")).ToList();
        idle = clips.First(c => c.name.ToLowerInvariant().Contains("idle"));
        Note($"model imported: {clips.Count} takes, idle = {idle.name}");
        return AssetDatabase.LoadAssetAtPath<GameObject>(path);
    }

    static Texture2D Tex(string name) => AssetDatabase.LoadAssetAtPath<Texture2D>($"{Dir}/textures/{name}.png");

    static readonly Dictionary<string, Material> materials = new Dictionary<string, Material>();

    static Material Painted(string mesh)
    {
        if (materials.TryGetValue(mesh, out var m)) return m;
        m = new Material(Shader.Find("Study/Figurine")) { name = mesh };
        m.SetFloat("_ShadowRadius", 0.024f * scale);
        m.SetTexture("_BaseMap", Tex(mesh + "_basecolor"));
        m.SetTexture("_RegionMap", Tex(mesh + "_region"));
        var entry = manifest.materials.FirstOrDefault(x => x.name == mesh);
        if (entry != null && !string.IsNullOrEmpty(entry.emissive))
        {
            m.SetTexture("_EmissionMap", Tex(Path.GetFileNameWithoutExtension(entry.emissive)));
            m.SetFloat("_EmissionStrength", entry.emissive_strength > 0 ? entry.emissive_strength : 1f);
            Note($"glow {mesh} x{m.GetFloat("_EmissionStrength")}");
        }
        AssetDatabase.CreateAsset(m, $"{Dir}/{mesh}.mat");
        return materials[mesh] = m;
    }

    class Figure { public GameObject root, go; public Bounds box; }

    static Figure Stand(GameObject model, AnimationClip idle, string name, float yaw)
    {
        var f = new Figure { root = new GameObject(name) };
        f.go = (GameObject)UnityEngine.Object.Instantiate(model, f.root.transform);
        foreach (var r in f.go.GetComponentsInChildren<SkinnedMeshRenderer>(true))
        {
            var solid = r.name.EndsWith("_LOD0");
            r.enabled = solid;                                       // LOD1 and the effects stay off
            if (!solid) continue;
            r.sharedMaterial = Painted(r.name.Substring(0, r.name.Length - 5));
            r.updateWhenOffscreen = true;
            r.shadowCastingMode = ShadowCastingMode.TwoSided;
        }
        idle.SampleAnimation(f.go, 0f);
        f.root.transform.rotation = Quaternion.Euler(0, yaw, 0);
        f.box = Measure(f.go);
        return f;
    }

    static Bounds Measure(GameObject go)
    {
        var box = new Bounds();
        var any = false;
        var mesh = new Mesh();
        foreach (var r in go.GetComponentsInChildren<SkinnedMeshRenderer>(true).Where(r => r.enabled))
        {
            r.BakeMesh(mesh, true);
            var m = Matrix4x4.TRS(r.transform.position, r.transform.rotation, Vector3.one);
            foreach (var v in mesh.vertices)
            {
                var w = m.MultiplyPoint3x4(v);
                if (!any) { box = new Bounds(w, Vector3.zero); any = true; } else box.Encapsulate(w);
            }
        }
        return box;
    }

    // ------------------------------------------------------------------ the set and the stills
    static Color Hex(string h) { ColorUtility.TryParseHtmlString(h, out var c); return c; }

    static Light Sun(string name, Color colour, float strength, Vector3 from, bool shadows)
    {
        var l = new GameObject(name).AddComponent<Light>();
        l.type = LightType.Directional;
        l.color = colour;
        l.intensity = strength;
        l.transform.rotation = Quaternion.LookRotation(-from.normalized);
        l.shadows = shadows ? LightShadows.Soft : LightShadows.None;
        l.shadowStrength = 1f;
        l.shadowBias = 0.02f;
        l.shadowNormalBias = 0.2f;
        return l;
    }

    static GameObject Quad(PrimitiveType type, string name, Material m)
    {
        var o = GameObject.CreatePrimitive(type);
        o.name = name;
        UnityEngine.Object.DestroyImmediate(o.GetComponent<Collider>());
        var r = o.GetComponent<MeshRenderer>();
        r.sharedMaterial = m;
        r.shadowCastingMode = ShadowCastingMode.Off;
        return o;
    }

    static void Shoot(GameObject model, AnimationClip idle)
    {
        EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
        materials.Clear();
        RenderSettings.ambientMode = AmbientMode.Trilight;
        RenderSettings.ambientSkyColor = Hex("#8a909c");
        RenderSettings.ambientEquatorColor = Hex("#77706c");
        RenderSettings.ambientGroundColor = Hex("#55463c");
        DynamicGI.UpdateEnvironment();

        // the camera stands on +Z looking back at the figures, so screen left is world +X
        var key = Sun("key", Hex("#ffeed8"), 1.28f, new Vector3(1.5f, 5.8f, 2.5f), true);
        Sun("fill", Hex("#d9e2f2"), 0.22f, new Vector3(-2.5f, 1.2f, 2.5f), false);
        Sun("rim", Hex("#cddcff"), 0.55f, new Vector3(-3.4f, 2.0f, -3.2f), false);
        RenderSettings.sun = key;

        var camera = new GameObject("camera").AddComponent<Camera>();
        camera.fieldOfView = 18;
        camera.nearClipPlane = 0.1f;
        camera.farClipPlane = 120;
        camera.clearFlags = CameraClearFlags.SolidColor;
        camera.backgroundColor = Hex("#6c6c6d");
        camera.allowMSAA = true;
        var extra = camera.GetUniversalAdditionalCameraData();
        extra.renderPostProcessing = true;
        extra.renderShadows = true;

        var profile = ScriptableObject.CreateInstance<VolumeProfile>();
        AssetDatabase.CreateAsset(profile, Dir + "/StudyVolume.asset");
        var tone = profile.Add<Tonemapping>(true);
        tone.mode.Override(TonemappingMode.Neutral);
        var grade = profile.Add<ColorAdjustments>(true);
        grade.postExposure.Override(0.12f);
        grade.contrast.Override(8f);
        grade.saturation.Override(2f);
        foreach (var c in profile.components) AssetDatabase.AddObjectToAsset(c, profile);
        var volume = new GameObject("grade").AddComponent<Volume>();
        volume.isGlobal = true;
        volume.sharedProfile = profile;

        var sweepMaterial = new Material(Shader.Find("Study/Sweep"));
        sweepMaterial.SetColor("_Centre", Hex("#8e8d8c"));
        sweepMaterial.SetColor("_Middle", Hex("#7d7c7c"));
        sweepMaterial.SetColor("_Edge", Hex("#555557"));
        AssetDatabase.CreateAsset(sweepMaterial, Dir + "/Sweep.mat");
        var sweep = Quad(PrimitiveType.Quad, "sweep", sweepMaterial);

        var floorMaterial = new Material(Shader.Find("Study/Floor"));
        floorMaterial.SetFloat("_Opacity", 0.15f);
        floorMaterial.SetFloat("_ShadowRadius", 0.09f * scale);
        AssetDatabase.CreateAsset(floorMaterial, Dir + "/Floor.mat");
        var floor = Quad(PrimitiveType.Plane, "floor", floorMaterial);
        floor.transform.localScale = new Vector3(3, 1, 3) * Mathf.Max(scale, 0.5f);

        var blobMaterial = new Material(Shader.Find("Study/Floor"));
        blobMaterial.SetFloat("_Opacity", 0.55f);
        blobMaterial.SetFloat("_Blob", 1f);
        AssetDatabase.CreateAsset(blobMaterial, Dir + "/Blob.mat");

        var left = Stand(model, idle, "front", -22f);
        var right = Stand(model, idle, "back", -158f);
        // true turns for a front / side / back reference plate: the camera looks down -Z, so screen right is -X and a
        // figure turned -90 degrees faces screen right
        var turnFront = Stand(model, idle, "turn front", 0f);
        var turnSide = Stand(model, idle, "turn side", -90f);
        var turnBack = Stand(model, idle, "turn back", 180f);
        var blobs = new Dictionary<Figure, GameObject>();
        foreach (var f in new[] { left, right, turnFront, turnSide, turnBack })
        {
            var b = Quad(PrimitiveType.Quad, f.root.name + " contact", blobMaterial);
            b.transform.rotation = Quaternion.Euler(90, 0, 0);
            blobs[f] = b;
        }
        Note($"posed bounds {left.box.size.ToString("F2")}");

        Directory.CreateDirectory(Root + "/review/unity");
        Take(camera, sweep, blobs, new[] { left, right }, "ref", 1600, 900);
        Take(camera, sweep, blobs, new[] { left }, "front", 1000, 1100);
        Take(camera, sweep, blobs, new[] { right }, "back", 1000, 1100);
        Take(camera, sweep, blobs, new[] { turnFront, turnSide, turnBack }, "turnaround", 2100, 900);
        Take(camera, sweep, blobs, new[] { left }, "face", 1000, 1000);
        if (File.Exists(Root + "/unity/debug.flag"))          // diagnostic stills, to tell paint from light
        {
            Shader.SetGlobalFloat("_StudyDebug", 1f); Take(camera, sweep, blobs, new[] { right }, "dbg_paint", 1000, 1100);
            Shader.SetGlobalFloat("_StudyDebug", 2f); Take(camera, sweep, blobs, new[] { right }, "dbg_noterm", 1000, 1100);
            Shader.SetGlobalFloat("_StudyDebug", 3f); Take(camera, sweep, blobs, new[] { right }, "dbg_noao", 1000, 1100);
            Shader.SetGlobalFloat("_StudyDebug", 0f);
        }

        foreach (var f in new[] { left, right }) { f.root.SetActive(true); }
        Place(new[] { left, right }, blobs);
        EditorSceneManager.SaveScene(UnityEngine.SceneManagement.SceneManager.GetActiveScene(), Dir + "/" + manifest.character + "_Studio.unity");
        AssetDatabase.SaveAssets();
    }

    /// Puts the figures side by side (screen order = list order) and returns their combined box.
    static Bounds Place(Figure[] figures, Dictionary<Figure, GameObject> blobs)
    {
        float gap = 0.12f * scale;
        var total = figures.Sum(f => f.box.size.x) + gap * (figures.Length - 1);
        var edge = total / 2;                                    // screen left is +X
        var all = new Bounds();
        for (int i = 0; i < figures.Length; i++)
        {
            var f = figures[i];
            var shift = edge - f.box.max.x;
            f.root.transform.position = new Vector3(shift, 0, 0);
            var box = new Bounds(f.box.center + new Vector3(shift, 0, 0), f.box.size);
            var blob = blobs[f];
            blob.transform.position = new Vector3(shift + f.box.center.x * 0.3f, 0.004f * scale, 0);
            blob.transform.localScale = new Vector3(f.box.size.x * 0.95f, f.box.size.z * 0.9f, 1);
            if (i == 0) all = box; else all.Encapsulate(box);
            edge -= f.box.size.x + gap;
        }
        return all;
    }

    static void Take(Camera camera, GameObject sweep, Dictionary<Figure, GameObject> blobs, Figure[] shown, string name, int w, int h)
    {
        foreach (var pair in blobs) { var on = shown.Contains(pair.Key); pair.Key.root.SetActive(on); pair.Value.SetActive(on); }
        var box = Place(shown, blobs);
        camera.aspect = w / (float)h;
        var half = Mathf.Tan(camera.fieldOfView * 0.5f * Mathf.Deg2Rad);
        var dist = Mathf.Max(box.size.y / 2 / half, box.size.x / 2 / (half * camera.aspect)) * 1.12f + box.size.z / 2;
        var target = box.center;
        var pitch = 11f;
        if (name == "face")                                      // head and shoulders: a slice of the figure's box
        {
            target = new Vector3(box.center.x, box.min.y + box.size.y * 0.62f, box.center.z + 0.07f * box.size.y);
            dist = box.size.y * 0.55f / 2 / half;
            pitch = 5f;
        }
        var back = Quaternion.Euler(-pitch, 0, 0) * Vector3.forward;
        camera.transform.position = target + back * dist;
        camera.transform.rotation = Quaternion.LookRotation(-back);
        var far = dist + 30f;
        sweep.transform.position = camera.transform.position + camera.transform.forward * far;
        sweep.transform.rotation = camera.transform.rotation;
        sweep.transform.localScale = new Vector3(2.2f * far * half * camera.aspect, 2.2f * far * half, 1);

        var big = new RenderTexture(w * 2, h * 2, 24, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB);
        var small = new RenderTexture(w, h, 0, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB);
        for (int pass = 0; pass < 2; pass++)                     // the first pass warms shaders and shadows up
        {
            var request = new RenderPipeline.StandardRequest { destination = big };
            if (RenderPipeline.SupportsRenderRequest(camera, request)) RenderPipeline.SubmitRenderRequest(camera, request);
            else { camera.targetTexture = big; camera.Render(); camera.targetTexture = null; }
        }
        Graphics.Blit(big, small);
        RenderTexture.active = small;
        var shot = new Texture2D(w, h, TextureFormat.RGB24, false);
        shot.ReadPixels(new Rect(0, 0, w, h), 0, 0);
        shot.Apply();
        RenderTexture.active = null;
        File.WriteAllBytes($"{Root}/review/unity/{name}.png", shot.EncodeToPNG());
        UnityEngine.Object.DestroyImmediate(big);
        UnityEngine.Object.DestroyImmediate(small);
        Note($"still review/unity/{name}.png");
    }
}
