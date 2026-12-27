#include "LLImportCommandlet.h"

#include "AssetRegistry/AssetRegistryModule.h"
#include "Engine/StaticMesh.h"
#include "Engine/Texture2D.h"
#include "HAL/FileManager.h"
#include "ImageUtils.h"
#include "MaterialEditingLibrary.h"
#include "Materials/MaterialInstanceConstant.h"
#include "MeshDescription.h"
#include "PhysicsEngine/BodySetup.h"
#include "Misc/FileHelper.h"
#include "Misc/PackageName.h"
#include "Misc/Paths.h"
#include "StaticMeshAttributes.h"
#include "UObject/SavePackage.h"
#include "UObject/StrongObjectPtr.h"

DEFINE_LOG_CATEGORY_STATIC(LogLLImport, Log, All);

namespace
{
	/** One material's worth of triangles from an .llm file. */
	struct FSection
	{
		FString Material;
		TArray<FVector3f> P, N;
		TArray<FVector2f> UV0, UV1;
		TArray<FColor> C;
		TArray<uint32> T;
	};

	bool ReadLLM(const FString& Path, TArray<FSection>& Out)
	{
		TArray<uint8> Bytes;
		if (!FFileHelper::LoadFileToArray(Bytes, *Path) || Bytes.Num() < 8 || FMemory::Memcmp(Bytes.GetData(), "LLM1", 4) != 0)
		{
			return false;
		}
		const uint8* D = Bytes.GetData();
		int64 O = 4;
		auto U32 = [&]() { uint32 V; FMemory::Memcpy(&V, D + O, 4); O += 4; return V; };
		const uint32 Num = U32();
		for (uint32 S = 0; S < Num; ++S)
		{
			FSection& Sec = Out.AddDefaulted_GetRef();
			Sec.Material = ANSI_TO_TCHAR(reinterpret_cast<const char*>(D + O));
			O += 32;
			const int32 NV = U32(), NT = U32();
			Sec.P.SetNumUninitialized(NV);
			Sec.N.SetNumUninitialized(NV);
			Sec.UV0.SetNumUninitialized(NV);
			Sec.UV1.SetNumUninitialized(NV);
			Sec.C.SetNumUninitialized(NV);
			Sec.T.SetNumUninitialized(NT * 3);
			const float* Pos = reinterpret_cast<const float*>(D + O);
			for (int32 I = 0; I < NV; ++I)
			{
				// East, north, up in metres -> Unreal's X, -Y, Z in centimetres.
				Sec.P[I] = FVector3f(Pos[I * 3] * 100.f, -Pos[I * 3 + 1] * 100.f, Pos[I * 3 + 2] * 100.f);
			}
			O += int64(NV) * 12;
			const int8* Nrm = reinterpret_cast<const int8*>(D + O);
			for (int32 I = 0; I < NV; ++I)
			{
				Sec.N[I] = FVector3f(Nrm[I * 3], -Nrm[I * 3 + 1], Nrm[I * 3 + 2]).GetSafeNormal(1e-6f, FVector3f::UpVector);
			}
			O += int64(NV) * 3;
			FMemory::Memcpy(Sec.UV0.GetData(), D + O, int64(NV) * 8);
			O += int64(NV) * 8;
			FMemory::Memcpy(Sec.UV1.GetData(), D + O, int64(NV) * 8);
			O += int64(NV) * 8;
			for (int32 I = 0; I < NV; ++I)
			{
				Sec.C[I] = FColor(D[O + I * 4], D[O + I * 4 + 1], D[O + I * 4 + 2], D[O + I * 4 + 3]);
			}
			O += int64(NV) * 4;
			FMemory::Memcpy(Sec.T.GetData(), D + O, int64(NT) * 12);
			O += int64(NT) * 12;
		}
		return true;
	}

	bool SaveAsset(UObject* Asset)
	{
		UPackage* Package = Asset->GetPackage();
		Package->MarkPackageDirty();
		FAssetRegistryModule::AssetCreated(Asset);
		const FString File = FPackageName::LongPackageNameToFilename(Package->GetName(), FPackageName::GetAssetPackageExtension());
		FSavePackageArgs Args;
		Args.TopLevelFlags = RF_Public | RF_Standalone;
		Args.SaveFlags = SAVE_NoError;
		return UPackage::SavePackage(Package, Asset, *File, Args);
	}

	template <class T>
	T* MakeAsset(const FString& PackagePath)
	{
		UPackage* Package = CreatePackage(*PackagePath);
		Package->FullyLoad();
		const FString Name = FPackageName::GetShortName(PackagePath);
		if (T* Old = FindObject<T>(Package, *Name))
		{
			return Old;
		}
		return NewObject<T>(Package, *Name, RF_Public | RF_Standalone);
	}

	UTexture2D* ImportTexture(const FString& File, const FString& PackagePath, bool bGroundPicture)
	{
		FImage Image;
		if (!FImageUtils::LoadImage(*File, Image))
		{
			UE_LOG(LogLLImport, Error, TEXT("Couldn't read %s"), *File);
			return nullptr;
		}
		const FString Name = FPaths::GetBaseFilename(File);
		UTexture2D* Tex = MakeAsset<UTexture2D>(PackagePath);
		Tex->PreEditChange(nullptr);
		const bool bNormal = Name.EndsWith(TEXT("_N"));
		const bool bColour = bGroundPicture || Name.EndsWith(TEXT("_C"));
		Image.ChangeFormat(ERawImageFormat::BGRA8, bColour ? EGammaSpace::sRGB : EGammaSpace::Linear);
		Tex->Source.Init(Image);
		Tex->SRGB = bColour;
		Tex->CompressionSettings = bNormal ? TC_Normalmap : bColour ? TC_BC7 : Name.Contains(TEXT("Number")) ? TC_Alpha : TC_Masks;
		Tex->LODGroup = bNormal ? TEXTUREGROUP_WorldNormalMap : TEXTUREGROUP_World;
		Tex->AddressX = Tex->AddressY = bGroundPicture ? TA_Clamp : TA_Wrap;
		if (Name.Contains(TEXT("Island")))
		{
			Tex->LODGroup = TEXTUREGROUP_UI;
			Tex->NeverStream = true;
		}
		if (Name.Contains(TEXT("Number")))
		{
			// TC_Alpha keeps the alpha channel: copy the grey letters into it.
			FImage A = Image;
			for (int64 I = 0, N = A.GetNumPixels(); I < N; ++I)
			{
				uint8* Px = A.RawData.GetData() + I * 4;
				Px[3] = Px[0];
			}
			Tex->Source.Init(A);
		}
		Tex->PostEditChange();
		SaveAsset(Tex);
		return Tex;
	}

	/** The game works out its own collisions, so scenery carries no physics data: that alone saves gigabytes. */
	bool DropPhysics(UStaticMesh* Mesh)
	{
		UBodySetup* B = Mesh->GetBodySetup();
		if (B && B->bNeverNeedsCookedCollisionData && B->CollisionTraceFlag == CTF_UseSimpleAsComplex)
		{
			return false;
		}
		Mesh->CreateBodySetup();
		B = Mesh->GetBodySetup();
		B->AggGeom.EmptyElements();
		B->CollisionTraceFlag = CTF_UseSimpleAsComplex;
		B->bNeverNeedsCookedCollisionData = true;
		B->bHasCookedCollisionData = false;
		B->InvalidatePhysicsData();
		return true;
	}

	struct FMeshOpts
	{
		bool bNanite = true;
		bool bKeepArea = false;
		bool bDistanceField = false;
		int32 PositionPrecision = MIN_int32;
	};

	UStaticMesh* ImportMesh(const FString& File, const FString& PackagePath, TFunctionRef<UMaterialInterface*(const FString&)> MaterialFor, const FMeshOpts& Opts)
	{
		TArray<FSection> Sections;
		if (!ReadLLM(File, Sections) || !Sections.Num())
		{
			UE_LOG(LogLLImport, Error, TEXT("Couldn't read %s"), *File);
			return nullptr;
		}

		FMeshDescription Desc;
		FStaticMeshAttributes Attr(Desc);
		Attr.Register();
		auto UVs = Attr.GetVertexInstanceUVs();
		UVs.SetNumChannels(2);
		Desc.SetNumUVChannels(2);
		auto Positions = Attr.GetVertexPositions();
		auto Normals = Attr.GetVertexInstanceNormals();
		auto Tangents = Attr.GetVertexInstanceTangents();
		auto Signs = Attr.GetVertexInstanceBinormalSigns();
		auto Colours = Attr.GetVertexInstanceColors();
		auto Slots = Attr.GetPolygonGroupMaterialSlotNames();

		int32 NV = 0, NT = 0;
		for (const FSection& S : Sections)
		{
			NV += S.P.Num();
			NT += S.T.Num() / 3;
		}
		Desc.ReserveNewVertices(NV);
		Desc.ReserveNewVertexInstances(NV);
		Desc.ReserveNewEdges(NT * 3);
		Desc.ReserveNewTriangles(NT);
		Desc.ReserveNewPolygons(NT);
		Desc.ReserveNewPolygonGroups(Sections.Num());

		TArray<FStaticMaterial> Materials;
		for (const FSection& S : Sections)
		{
			const FPolygonGroupID Group = Desc.CreatePolygonGroup();
			const FName Slot(*S.Material);
			Slots[Group] = Slot;
			Materials.Emplace(MaterialFor(S.Material), Slot, Slot);

			TArray<FVector3f> TanU, TanV;
			TanU.SetNumZeroed(S.P.Num());
			TanV.SetNumZeroed(S.P.Num());
			for (int32 I = 0; I + 2 < S.T.Num(); I += 3)
			{
				const uint32 A = S.T[I], B = S.T[I + 1], C = S.T[I + 2];
				const FVector3f E1 = S.P[B] - S.P[A], E2 = S.P[C] - S.P[A];
				const FVector2f D1 = S.UV0[B] - S.UV0[A], D2 = S.UV0[C] - S.UV0[A];
				const float Det = D1.X * D2.Y - D2.X * D1.Y;
				if (FMath::Abs(Det) < 1e-12f)
				{
					continue;
				}
				const FVector3f U = (E1 * D2.Y - E2 * D1.Y) / Det, V = (E2 * D1.X - E1 * D2.X) / Det;
				for (uint32 K : {A, B, C})
				{
					TanU[K] += U;
					TanV[K] += V;
				}
			}

			TArray<FVertexInstanceID> Ids;
			Ids.SetNumUninitialized(S.P.Num());
			for (int32 I = 0; I < S.P.Num(); ++I)
			{
				const FVertexID Vert = Desc.CreateVertex();
				Positions[Vert] = S.P[I];
				const FVertexInstanceID Id = Desc.CreateVertexInstance(Vert);
				Ids[I] = Id;
				const FVector3f N = S.N[I];
				FVector3f T = (TanU[I] - N * FVector3f::DotProduct(N, TanU[I])).GetSafeNormal();
				if (T.IsNearlyZero())
				{
					T = FVector3f::CrossProduct(FMath::Abs(N.Z) < 0.9f ? FVector3f::UpVector : FVector3f::ForwardVector, N).GetSafeNormal();
				}
				Normals[Id] = N;
				Tangents[Id] = T;
				Signs[Id] = FVector3f::DotProduct(FVector3f::CrossProduct(N, T), TanV[I]) < 0.f ? -1.f : 1.f;
				UVs.Set(Id, 0, S.UV0[I]);
				UVs.Set(Id, 1, S.UV1[I]);
				Colours[Id] = FVector4f(FLinearColor(S.C[I]));
			}
			for (int32 I = 0; I + 2 < S.T.Num(); I += 3)
			{
				const uint32 A = S.T[I], B = S.T[I + 1], C = S.T[I + 2];
				if (A == B || B == C || A == C)
				{
					continue;
				}
				Desc.CreateTriangle(Group, {Ids[A], Ids[B], Ids[C]});
			}
		}
		if (Opts.bNanite && NV > 20000 && NV < 300000)
		{
			// The builder spends about 20 seconds re-ordering index buffers for meshes numbered below 300,000.
			// Nanite makes its own, so one spare corner with a high number skips that.
			Desc.CreateVertexInstanceWithID(FVertexInstanceID(300001), FVertexID(0));
		}

		UStaticMesh* Mesh = MakeAsset<UStaticMesh>(PackagePath);
		Mesh->PreEditChange(nullptr);
		Mesh->SetNumSourceModels(1);
		FStaticMeshSourceModel& Model = Mesh->GetSourceModel(0);
		Model.BuildSettings.bRecomputeNormals = false;
		Model.BuildSettings.bRecomputeTangents = false;
		Model.BuildSettings.bRemoveDegenerates = true;
		Model.BuildSettings.bGenerateLightmapUVs = false;
		Model.BuildSettings.bUseFullPrecisionUVs = true;
		Model.BuildSettings.DistanceFieldResolutionScale = Opts.bDistanceField ? 1.f : 0.f;
		Mesh->SetStaticMaterials(Materials);
		Mesh->GetSectionInfoMap().Clear();
		for (int32 I = 0; I < Materials.Num(); ++I)
		{
			Mesh->GetSectionInfoMap().Set(0, I, FMeshSectionInfo(I));
		}
		Mesh->CreateMeshDescription(0, MoveTemp(Desc));
		Mesh->CommitMeshDescription(0);
		FMeshNaniteSettings Nanite = Mesh->GetNaniteSettings();
		// Nanite can't draw see-through materials, so anything with clear glass is a plain mesh.
		const bool bClear = Materials.ContainsByPredicate([](const FStaticMaterial& M) { return M.MaterialInterface && IsTranslucentBlendMode(M.MaterialInterface->GetBlendMode()); });
		Nanite.bEnabled = Opts.bNanite && !bClear;
		Nanite.ShapePreservation = Opts.bKeepArea ? ENaniteShapePreservation::PreserveArea : ENaniteShapePreservation::None;
		Nanite.PositionPrecision = Opts.PositionPrecision;
		Nanite.FallbackTarget = ENaniteFallbackTarget::PercentTriangles;
		Nanite.FallbackPercentTriangles = Nanite.bEnabled ? (NT > 20000 ? 0.08f : 0.5f) : 1.f;
		Mesh->SetNaniteSettings(Nanite);
		Mesh->SetLightMapCoordinateIndex(0);
		DropPhysics(Mesh);
		Mesh->NeverStream = false;
		Mesh->Build(true);
		Mesh->PostEditChange();
		SaveAsset(Mesh);
		return Mesh;
	}

	bool Newer(const FString& Source, const FString& PackagePath)
	{
		const FString Asset = FPackageName::LongPackageNameToFilename(PackagePath, FPackageName::GetAssetPackageExtension());
		IFileManager& FM = IFileManager::Get();
		return !FM.FileExists(*Asset) || FM.GetTimeStamp(*Source) > FM.GetTimeStamp(*Asset);
	}
}

int32 ULLImportCommandlet::Main(const FString& Params)
{
	const double Start = FPlatformTime::Seconds();
	FString TexDir, CityDir, KitDir, OnlyList;
	FParse::Value(*Params, TEXT("Textures="), TexDir);
	FParse::Value(*Params, TEXT("City="), CityDir);
	FParse::Value(*Params, TEXT("Kit="), KitDir);
	FParse::Value(*Params, TEXT("Only="), OnlyList, false);
	const bool bForce = FParse::Param(*Params, TEXT("Force"));
	TArray<FString> Only;
	OnlyList.ParseIntoArray(Only, TEXT(","));
	IFileManager& FM = IFileManager::Get();
	int32 Done = 0, Skipped = 0, Failed = 0;
	auto Count = [&](UObject* O) { O ? ++Done : ++Failed; if ((Done + Failed) % 25 == 0) { UE_LOG(LogLLImport, Display, TEXT("LL imported %d, skipped %d, failed %d (%.0fs)"), Done, Skipped, Failed, FPlatformTime::Seconds() - Start); CollectGarbage(RF_NoFlags); } };

	if (!TexDir.IsEmpty())
	{
		TArray<FString> Files;
		FM.FindFiles(Files, *(TexDir / TEXT("T_*.png")), true, false);
		for (const FString& F : Files)
		{
			const FString Pkg = TEXT("/Game/Textures/") + FPaths::GetBaseFilename(F);
			if (bForce || Newer(TexDir / F, Pkg))
			{
				Count(ImportTexture(TexDir / F, Pkg, false));
			}
			else
			{
				++Skipped;
			}
		}
	}

	auto Load = [](const FString& Path) { return LoadObject<UMaterialInterface>(nullptr, *Path, nullptr, LOAD_NoWarn | LOAD_Quiet); };
	TSet<FString> Missing;
	auto CityMaterial = [&](const FString& Name) -> UMaterialInterface*
	{
		UMaterialInterface* M = Load(FString::Printf(TEXT("/Game/Materials/City/MI_%s.MI_%s"), *Name, *Name));
		if (!M)
		{
			Missing.Add(Name);
		}
		return M;
	};

	if (!CityDir.IsEmpty())
	{
		TStrongObjectPtr<UMaterialInterface> GroundParent(Load(TEXT("/Game/Materials/M_Ground.M_Ground")));
		TArray<FString> Files;
		FM.FindFiles(Files, *(CityDir / TEXT("*.llm")), true, false);
		Files.Sort();
		for (const FString& F : Files)
		{
			const FString Base = FPaths::GetBaseFilename(F);
			const FString Tile = Base.Mid(2);
			const TCHAR Kind = Base[0];
			if (Only.Num() && !Only.Contains(Tile))
			{
				continue;
			}
			const FString Pkg = FString::Printf(TEXT("/Game/City/%c/SM_%s"), Kind, *Base);
			if (!bForce && !Newer(CityDir / F, Pkg))
			{
				// The ground's shape hasn't changed, but its picture may have been repainted.
				const FString Png = CityDir / (Base + TEXT(".png")), Tex = TEXT("/Game/City/G/T_") + Base;
				if (Kind == TEXT('G') && Newer(Png, Tex))
				{
					Count(ImportTexture(Png, Tex, true));
				}
				else
				{
					++Skipped;
				}
				continue;
			}
			UMaterialInstanceConstant* Ground = nullptr;
			if (Kind == TEXT('G'))
			{
				UTexture2D* Picture = ImportTexture(CityDir / (Base + TEXT(".png")), TEXT("/Game/City/G/T_") + Base, true);
				Ground = MakeAsset<UMaterialInstanceConstant>(TEXT("/Game/City/G/MI_") + Base);
				Ground->SetParentEditorOnly(GroundParent.Get());
				if (Picture)
				{
					Ground->SetTextureParameterValueEditorOnly(FMaterialParameterInfo(TEXT("Picture")), Picture);
				}
				Ground->PostEditChange();
				SaveAsset(Ground);
			}
			FMeshOpts Opts;
			// Road paint is thin and scattered: keep its area as it's simplified, so it fades instead of vanishing.
			Opts.bKeepArea = Kind == TEXT('M');
			Opts.PositionPrecision = 1;
			Count(ImportMesh(CityDir / F, Pkg, [&](const FString& Name) -> UMaterialInterface* { return Name == TEXT("Ground") ? Ground : CityMaterial(Name); }, Opts));
		}
	}

	if (!KitDir.IsEmpty())
	{
		TArray<FString> Files;
		FM.FindFilesRecursive(Files, *KitDir, TEXT("*.llm"), true, false);
		Files.Sort();
		for (const FString& F : Files)
		{
			FString Rel = F;
			FPaths::MakePathRelativeTo(Rel, *(KitDir / TEXT("")));
			const FString Category = FPaths::GetPath(Rel);
			const FString Base = FPaths::GetBaseFilename(F);
			if (Only.Num() && !Only.ContainsByPredicate([&](const FString& S) { return Base.Contains(S); }))
			{
				continue;
			}
			const FString Pkg = FString::Printf(TEXT("/Game/Kit/%s/%s"), *Category, *Base);
			if (!bForce && !Newer(F, Pkg))
			{
				++Skipped;
				continue;
			}
			FMeshOpts Opts;
			Opts.bNanite = true;
			Opts.bKeepArea = Category == TEXT("nature");
			Count(ImportMesh(F, Pkg, [&](const FString& Name) -> UMaterialInterface*
			{
				UMaterialInterface* M = Load(FString::Printf(TEXT("/Game/Materials/Kit/MI_%s.MI_%s"), *Name, *Name));
				if (!M)
				{
					Missing.Add(Name);
				}
				return M;
			}, Opts));
		}
	}

	if (FParse::Param(*Params, TEXT("Tidy")))
	{
		// Bring meshes imported by an older version of this commandlet up to date.
		TArray<FAssetData> All;
		IAssetRegistry& Registry = FModuleManager::LoadModuleChecked<FAssetRegistryModule>(TEXT("AssetRegistry")).Get();
		Registry.SearchAllAssets(true);
		for (const TCHAR* Folder : {TEXT("/Game/City"), TEXT("/Game/Kit")})
		{
			Registry.GetAssetsByPath(Folder, All, true);
		}
		for (const FAssetData& A : All)
		{
			if (UStaticMesh* Mesh = A.AssetClassPath == UStaticMesh::StaticClass()->GetClassPathName() ? Cast<UStaticMesh>(A.GetAsset()) : nullptr)
			{
				DropPhysics(Mesh) ? Count(SaveAsset(Mesh) ? Mesh : nullptr) : void(++Skipped);
			}
		}
	}

	if (Missing.Num())
	{
		UE_LOG(LogLLImport, Error, TEXT("LL materials missing: %s"), *FString::Join(Missing.Array(), TEXT(", ")));
	}
	UE_LOG(LogLLImport, Display, TEXT("LL import finished: %d made, %d up to date, %d failed, %.0f s"), Done, Skipped, Failed, FPlatformTime::Seconds() - Start);
	return Failed ? 1 : 0;
}
