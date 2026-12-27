#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "LLGameMode.generated.h"

UCLASS()
class LIFELONGLOOP_API ALLGameMode : public AGameModeBase
{
	GENERATED_BODY()

public:
	ALLGameMode();
	virtual void StartPlay() override;
};
