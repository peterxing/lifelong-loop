using UnrealBuildTool;

public class LifelongLoopEditorTarget : TargetRules
{
	public LifelongLoopEditorTarget(TargetInfo Target) : base(Target)
	{
		Type = TargetType.Editor;
		DefaultBuildSettings = BuildSettingsVersion.Latest;
		IncludeOrderVersion = EngineIncludeOrderVersion.Latest;
		ExtraModuleNames.Add("LifelongLoop");
		ExtraModuleNames.Add("LifelongLoopEditor");
	}
}
