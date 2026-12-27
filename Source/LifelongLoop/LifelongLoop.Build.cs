using UnrealBuildTool;

public class LifelongLoop : ModuleRules
{
	public LifelongLoop(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		bUseUnity = false;  // small helpers in different files share names, so compile each file on its own

		PublicDependencyModuleNames.AddRange(new[]
		{
			"Core", "CoreUObject", "Engine", "InputCore", "Slate", "SlateCore", "Json", "JsonUtilities", "ApplicationCore", "AssetRegistry", "RenderCore", "RHI"
		});
	}
}
