#pragma once

#include "Commandlets/Commandlet.h"
#include "LLImportCommandlet.generated.h"

/**
 * Turns the map builder's files into Unreal assets.
 *
 *   UnrealEditor-Cmd LifelongLoop.uproject -run=LLImport -Textures=<folder> -City=<folder> -Kit=<folder> [-Only=17_11,13_7] [-Force]
 *
 * -Textures  T_*.png            -> /Game/Textures
 * -City      G_/B_/M_*.llm, png -> /Game/City
 * -Kit       <category>/*.llm   -> /Game/Kit/<category>
 */
UCLASS()
class ULLImportCommandlet : public UCommandlet
{
	GENERATED_BODY()

public:
	virtual int32 Main(const FString& Params) override;
};
