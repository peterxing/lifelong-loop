using UnrealBuildTool;

public class LifelongLoopTarget : TargetRules
{
	public LifelongLoopTarget(TargetInfo Target) : base(Target)
	{
		Type = TargetType.Game;
		DefaultBuildSettings = BuildSettingsVersion.Latest;
		IncludeOrderVersion = EngineIncludeOrderVersion.Latest;
		ExtraModuleNames.Add("LifelongLoop");
	}
}
