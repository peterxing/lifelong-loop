using UnrealBuildTool;

public class LifelongLoop : ModuleRules
{
	public LifelongLoop(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;

		PublicDependencyModuleNames.AddRange(new[]
		{
			"Core", "CoreUObject", "Engine", "InputCore", "Slate", "SlateCore", "Json", "JsonUtilities", "ApplicationCore", "AssetRegistry", "RenderCore", "RHI"
		});
	}
}
