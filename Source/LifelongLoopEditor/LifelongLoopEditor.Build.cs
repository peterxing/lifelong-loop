using UnrealBuildTool;

public class LifelongLoopEditor : ModuleRules
{
	public LifelongLoopEditor(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;

		PrivateDependencyModuleNames.AddRange(new[]
		{
			"Core", "CoreUObject", "Engine", "UnrealEd", "AssetRegistry", "MeshDescription", "StaticMeshDescription",
			"ImageCore", "ImageWrapper", "MaterialEditor", "Json"
		});
	}
}
